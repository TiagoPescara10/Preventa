"""Serializers de pedidos: validan formato y tipos de la entrada y arman la salida.

Acá no van reglas de negocio.
"""

from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.clientes.models import Cliente
from apps.clientes.serializers import ZonaResumenSerializer

from . import services
from .fechas import corte_de
from .models import EstadoPedido, HistorialEstado, ItemPedido, ModificacionPedido, Pedido


@extend_schema_field(OpenApiTypes.INT)
class CantidadField(serializers.Field):
    """Pasa la cantidad tal como llega: la RN-07 (entero de 1 a 999) la valida el servicio,
    así una cantidad 0, decimal o negativa responde con el código RN-07 y el ítem."""

    def to_internal_value(self, data):
        return data

    def to_representation(self, value):
        return value


class ItemEntradaSerializer(serializers.Serializer):
    producto = serializers.IntegerField(min_value=1)
    cantidad = CantidadField()


def campo_cliente(**kwargs) -> serializers.PrimaryKeyRelatedField:
    """El comercio a cuyo nombre se pide (ADMIN y OPERADOR, HU-11).

    Acepta comercios inactivos a propósito: así el servicio responde el 403 de RN-09
    con su mensaje, igual que si pidiera el propio comercio.
    """
    return serializers.PrimaryKeyRelatedField(
        queryset=Cliente.objects.select_related("zona", "lista_precios"),
        error_messages={
            "required": "Elegí el cliente del pedido.",
            "null": "Elegí el cliente del pedido.",
            "does_not_exist": "No existe el cliente {pk_value}.",
            "incorrect_type": "El cliente tiene que ser un id.",
        },
        **kwargs,
    )


class ConClienteParaStaff(serializers.Serializer):
    """Agrega `cliente` obligatorio para ADMIN y OPERADOR.

    Para el CLIENTE el campo no existe: siempre pide para su comercio y un `cliente` que
    mande se ignora (como `lista` en el catálogo). Pasar `context={"es_staff": bool}`;
    sin contexto se toma como CLIENTE.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.context.get("es_staff", False):
            self.fields["cliente"] = campo_cliente(
                help_text="Id del comercio (obligatorio para ADMIN y OPERADOR; el CLIENTE no "
                "lo manda: se usa su comercio)"
            )


class CrearPedidoSerializer(ConClienteParaStaff):
    """Lo que se manda para confirmar un pedido.

    Precios, subtotales y total no se leen (RN-08): si vienen en el request, se ignoran.
    `items` puede venir vacío para que la RN-07 responda con su código.
    """

    items = ItemEntradaSerializer(many=True, allow_empty=True)
    observaciones = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )


class ModificarPedidoSerializer(serializers.Serializer):
    """Los ítems nuevos del pedido: reemplazan a los actuales (HU-12).

    Igual que al crear, precios y totales no se leen (RN-08) e `items` puede venir vacío
    para que la RN-07 responda con su código.
    """

    items = ItemEntradaSerializer(many=True, allow_empty=True)


class CancelarPedidoSerializer(serializers.Serializer):
    """El motivo de la cancelación: opcional antes del corte, obligatorio después (RN-11,
    lo controla el servicio)."""

    motivo = serializers.CharField(
        max_length=500, required=False, allow_blank=True, allow_null=True, default=""
    )


class CrearPedidoDocSerializer(CrearPedidoSerializer):
    """Solo para el esquema de la API: muestra `cliente` (opcional en el esquema porque el
    CLIENTE no lo manda)."""

    cliente = serializers.IntegerField(
        required=False,
        help_text="Id del comercio: obligatorio para ADMIN y OPERADOR; el CLIENTE no lo manda.",
    )


MAXIMO_PEDIDOS_MASIVO = 200


def campo_estado() -> serializers.ChoiceField:
    """El estado al que se quiere pasar. Que la transición sea válida lo decide el servicio
    (RN-10, 409); acá solo se valida que el estado exista."""
    return serializers.ChoiceField(
        choices=EstadoPedido.choices,
        error_messages={
            "required": "Elegí el estado nuevo.",
            "invalid_choice": "El estado «{input}» no existe.",
        },
    )


class CambiarEstadoSerializer(serializers.Serializer):
    """Lo que se manda para cambiar el estado de un pedido (HU-13)."""

    estado = campo_estado()
    motivo = serializers.CharField(
        max_length=500, required=False, allow_blank=True, allow_null=True, default=""
    )


class CambiarEstadoMasivoSerializer(serializers.Serializer):
    """Lo que se manda para cambiar el estado de varios pedidos a la vez (HU-13).

    Los ids tienen que existir y no repetirse, hasta MAXIMO_PEDIDOS_MASIVO por request.
    """

    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=MAXIMO_PEDIDOS_MASIVO,
        error_messages={
            "required": "Elegí al menos un pedido.",
            "empty": "Elegí al menos un pedido.",
            "max_length": f"Podés cambiar hasta {MAXIMO_PEDIDOS_MASIVO} pedidos a la vez.",
        },
    )
    estado = campo_estado()

    def validate_ids(self, ids):
        repetidos = sorted({i for i in ids if ids.count(i) > 1})
        if repetidos:
            raise serializers.ValidationError(
                f"Hay pedidos repetidos: {', '.join(map(str, repetidos))}."
            )
        existentes = set(Pedido.objects.filter(pk__in=ids).values_list("pk", flat=True))
        faltan = [i for i in ids if i not in existentes]
        if faltan:
            raise serializers.ValidationError(
                f"No existen los pedidos {', '.join(map(str, faltan))}."
            )
        return ids


class ProximaEntregaFiltroSerializer(ConClienteParaStaff):
    """Query params de proxima-entrega: `cliente` obligatorio para ADMIN y OPERADOR."""


class ItemPedidoSerializer(serializers.ModelSerializer):
    producto = serializers.IntegerField(source="producto_id", read_only=True)
    codigo = serializers.CharField(source="producto.codigo", read_only=True)
    nombre = serializers.CharField(source="producto.nombre", read_only=True)
    presentacion = serializers.CharField(source="producto.presentacion", read_only=True)

    class Meta:
        model = ItemPedido
        fields = [
            "producto",
            "codigo",
            "nombre",
            "presentacion",
            "cantidad",
            "precio_unitario",
            "subtotal",
        ]
        read_only_fields = fields


class HistorialEstadoSerializer(serializers.ModelSerializer):
    usuario = serializers.CharField(source="usuario.nombre", read_only=True)

    class Meta:
        model = HistorialEstado
        fields = ["estado_anterior", "estado_nuevo", "usuario", "fecha", "motivo"]
        read_only_fields = fields


class ModificacionPedidoSerializer(serializers.ModelSerializer):
    usuario = serializers.CharField(source="usuario.nombre", read_only=True)

    class Meta:
        model = ModificacionPedido
        fields = ["fecha", "usuario", "total_anterior", "total_nuevo", "cambios"]
        read_only_fields = fields


class PedidoSerializer(serializers.ModelSerializer):
    """Detalle de un pedido: ítems, historial de estados, modificaciones y corte.

    - `corte`: hasta cuándo se puede modificar o cancelar (RN-03), en hora de Córdoba.
    - `zona` y `monto_minimo`: los de la zona copiada en el pedido, que es el mínimo que
      exige la RN-01 al modificarlo (para la barra de mínimo del editor).
    - `puede_modificar`: si todavía se pueden cambiar los ítems (CONFIRMADO y antes del
      corte; igual para los tres roles).
    - `puede_cancelar`: si el usuario del request lo puede cancelar: antes del corte
      cualquiera de los tres roles; pasado el corte o en preparación, solo ADMIN (RN-11).
    Se calculan con `context["ahora"]` si viene, o con la hora actual, y
    `context["usuario"]`.
    """

    comercio = serializers.CharField(source="cliente.nombre_fantasia", read_only=True)
    zona = serializers.CharField(source="zona.nombre", read_only=True)
    monto_minimo = serializers.DecimalField(
        source="zona.monto_minimo", max_digits=12, decimal_places=2, read_only=True
    )
    corte = serializers.SerializerMethodField()
    puede_modificar = serializers.SerializerMethodField()
    puede_cancelar = serializers.SerializerMethodField()
    items = ItemPedidoSerializer(many=True, read_only=True)
    historial = HistorialEstadoSerializer(many=True, read_only=True)
    modificaciones = ModificacionPedidoSerializer(many=True, read_only=True)

    class Meta:
        model = Pedido
        fields = [
            "id",
            "numero",
            "cliente",
            "comercio",
            "zona",
            "monto_minimo",
            "fecha_entrega",
            "corte",
            "puede_modificar",
            "puede_cancelar",
            "estado",
            "total",
            "observaciones",
            "items",
            "historial",
            "modificaciones",
        ]
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.DATETIME)
    def get_corte(self, pedido):
        return serializers.DateTimeField().to_representation(
            corte_de(pedido.fecha_entrega, pedido.zona)
        )

    def get_puede_modificar(self, pedido) -> bool:
        return services.puede_modificarse(pedido, self._ahora())

    def get_puede_cancelar(self, pedido) -> bool:
        return services.puede_cancelarse(pedido, self.context["usuario"], self._ahora())

    def _ahora(self):
        return self.context.get("ahora") or timezone.now()


class PedidoResumenSerializer(serializers.ModelSerializer):
    """Un renglón del listado de pedidos."""

    comercio = serializers.CharField(source="cliente.nombre_fantasia", read_only=True)
    zona = serializers.CharField(
        source="zona.nombre", read_only=True, help_text="Zona copiada en el pedido al confirmarlo"
    )
    cantidad_items = serializers.IntegerField(read_only=True)

    class Meta:
        model = Pedido
        fields = [
            "id",
            "numero",
            "cliente",
            "comercio",
            "zona",
            "fecha_entrega",
            "estado",
            "total",
            "cantidad_items",
        ]
        read_only_fields = fields


class PedidoFiltroSerializer(serializers.Serializer):
    """Query params del listado de pedidos.

    `zona`, `cliente` y `search` son solo para ADMIN y OPERADOR: para el CLIENTE no
    existen y lo que mande se ignora. Pasar `context={"es_staff": bool}`.
    """

    estado = serializers.ChoiceField(
        choices=EstadoPedido.choices,
        required=False,
        error_messages={"invalid_choice": "El estado «{input}» no existe."},
    )
    fecha_desde = serializers.DateField(
        required=False, help_text="Fecha de entrega desde (incluida), AAAA-MM-DD"
    )
    fecha_hasta = serializers.DateField(
        required=False, help_text="Fecha de entrega hasta (incluida), AAAA-MM-DD"
    )
    zona = serializers.IntegerField(
        required=False, min_value=1, help_text="Id de la zona (ADMIN y OPERADOR)"
    )
    cliente = serializers.IntegerField(
        required=False, min_value=1, help_text="Id del comercio (ADMIN y OPERADOR)"
    )
    search = serializers.CharField(
        required=False,
        allow_blank=True,  # el buscador vacío del frontend manda ?search= : sin filtro
        help_text="Busca en el número o el nombre del comercio (ADMIN y OPERADOR)",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.context.get("es_staff", True):
            for nombre in ("zona", "cliente", "search"):
                self.fields.pop(nombre)

    def validate(self, datos):
        desde, hasta = datos.get("fecha_desde"), datos.get("fecha_hasta")
        if desde and hasta and desde > hasta:
            raise serializers.ValidationError(
                {"fecha_hasta": "La fecha hasta no puede ser anterior a la fecha desde."}
            )
        return datos


class PedidoExistenteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pedido
        fields = ["id", "numero"]
        read_only_fields = fields


class ProximaEntregaSerializer(serializers.Serializer):
    """La entrega a la que iría un pedido confirmado ahora (para el carrito del CLIENTE).

    `pedido_existente` es el pedido no cancelado que ya tiene para esa fecha (RN-04), o
    null: si hay uno, confirmar otro responde 409.
    """

    fecha_entrega = serializers.DateField(read_only=True)
    corte = serializers.DateTimeField(read_only=True)
    zona = serializers.CharField(read_only=True)
    monto_minimo = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    pedido_existente = PedidoExistenteSerializer(read_only=True, allow_null=True)


# --- Panel de pedidos del día (HU-15) ----------------------------------------------------


class FechaZonaFiltroSerializer(serializers.Serializer):
    """Query params comunes al panel y al consolidado. Sin `fecha`, la vista usa el próximo
    reparto (`selectors.fecha_del_panel`)."""

    fecha = serializers.DateField(
        required=False,
        help_text=(
            "Fecha de entrega, AAAA-MM-DD. Si no se manda: el próximo día de reparto desde "
            "hoy (incluido) de la zona elegida o, sin zona, de alguna zona activa."
        ),
    )
    zona = serializers.IntegerField(required=False, min_value=1, help_text="Id de la zona")


class PanelFiltroSerializer(FechaZonaFiltroSerializer):
    """Query params del panel."""

    estado = serializers.ChoiceField(
        choices=EstadoPedido.choices,
        required=False,
        error_messages={"invalid_choice": "El estado «{input}» no existe."},
        help_text="Filtra cantidad, monto y bultos (no `por_estado`)",
    )


class ClienteSinPedidoSerializer(serializers.ModelSerializer):
    zona = serializers.CharField(source="zona.nombre")

    class Meta:
        model = Cliente
        fields = ["id", "nombre_fantasia", "razon_social", "telefono", "zona"]


class PorEstadoSerializer(serializers.Serializer):
    """Cantidad de pedidos de la fecha y zona en cada estado (todos, con 0 si no hay)."""

    def get_fields(self):
        return {valor: serializers.IntegerField() for valor in EstadoPedido.values}


class PanelSerializer(serializers.Serializer):
    fecha = serializers.DateField()
    zona = serializers.IntegerField(allow_null=True)
    estado = serializers.CharField(allow_null=True)
    cantidad_pedidos = serializers.IntegerField(help_text="Sin contar CANCELADO ni NO_ENTREGADO")
    monto_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, help_text="Sin contar CANCELADO ni NO_ENTREGADO"
    )
    bultos = serializers.IntegerField(
        help_text="Suma de las cantidades de los ítems, sin contar CANCELADO ni NO_ENTREGADO"
    )
    por_estado = PorEstadoSerializer()
    clientes_sin_pedido = ClienteSinPedidoSerializer(many=True)


# --- Consolidado de armado (HU-16, RN-13) --------------------------------------------------


class FilaConsolidadoSerializer(serializers.Serializer):
    producto = serializers.IntegerField()
    codigo = serializers.CharField()
    nombre = serializers.CharField()
    presentacion = serializers.CharField()
    categoria = serializers.CharField()
    bultos = serializers.IntegerField()


class HojaConsolidadoSerializer(serializers.Serializer):
    zona = ZonaResumenSerializer()
    cantidad_pedidos = serializers.IntegerField()
    total_bultos = serializers.IntegerField()
    filas = FilaConsolidadoSerializer(many=True)


class ConsolidadoSerializer(serializers.Serializer):
    fecha = serializers.DateField()
    zona = serializers.IntegerField(allow_null=True)
    cantidad_pedidos = serializers.IntegerField(help_text="Pedidos incluidos, de todas las hojas")
    total_bultos = serializers.IntegerField(help_text="Bultos de todas las hojas")
    zonas = HojaConsolidadoSerializer(many=True)
