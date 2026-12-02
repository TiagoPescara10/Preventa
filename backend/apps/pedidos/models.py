"""Modelos de la app pedidos: Pedido, ItemPedido, HistorialEstado, ModificacionPedido y
ContadorPedidos.

Las reglas (RN-xx) se aplican en services.py. Las restricciones de la base que se definen
acá son el respaldo: si algo se saltea los servicios (SQL directo, un bug), la base lo
rechaza igual.

Los pedidos no tienen baja lógica: un pedido que no sigue se CANCELA (queda en el
historial) y nunca se borra.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from core.models import TimeStampedModel

CANTIDAD_MINIMA = 1
CANTIDAD_MAXIMA = 999  # RN-07: bultos por ítem

PREFIJO_NUMERO = "A"  # RN-14: A-1001, A-1002…
PRIMER_NUMERO = 1001


class EstadoPedido(models.TextChoices):
    """Estados del pedido. Nace CONFIRMADO y solo avanza (ver el diagrama de la especificación)."""

    CONFIRMADO = "CONFIRMADO", "Confirmado"
    EN_PREPARACION = "EN_PREPARACION", "En preparación"
    DESPACHADO = "DESPACHADO", "Despachado"
    ENTREGADO = "ENTREGADO", "Entregado"
    NO_ENTREGADO = "NO_ENTREGADO", "No entregado"
    CANCELADO = "CANCELADO", "Cancelado"


# RN-10: transiciones permitidas. CANCELADO, ENTREGADO y NO_ENTREGADO son finales.
# La cancelación de EN_PREPARACION es la del administrador después del corte (RN-11).
# Son tuplas (no sets) para que el orden sea fijo y la restricción de la base no cambie
# entre ejecuciones de makemigrations.
TRANSICIONES = {
    EstadoPedido.CONFIRMADO: (EstadoPedido.EN_PREPARACION, EstadoPedido.CANCELADO),
    EstadoPedido.EN_PREPARACION: (EstadoPedido.DESPACHADO, EstadoPedido.CANCELADO),
    EstadoPedido.DESPACHADO: (EstadoPedido.ENTREGADO, EstadoPedido.NO_ENTREGADO),
    EstadoPedido.ENTREGADO: (),
    EstadoPedido.NO_ENTREGADO: (),
    EstadoPedido.CANCELADO: (),
}


def _transicion_permitida() -> Q:
    """Condición de la base: el par (anterior, nuevo) es una transición del diagrama.

    Exige `estado_anterior` no nulo de forma explícita: en SQL, comparar NULL da NULL y un
    CHECK que da NULL deja pasar la fila.
    """
    pares = Q()
    for anterior, siguientes in TRANSICIONES.items():
        for nuevo in siguientes:
            pares |= Q(estado_anterior=anterior, estado_nuevo=nuevo)
    return Q(estado_anterior__isnull=False) & pares


class Pedido(TimeStampedModel):
    """Un pedido de un comercio para una fecha de entrega.

    - `numero` es único y correlativo (RN-14); lo asigna services.siguiente_numero_pedido().
    - `zona` es una copia de la zona del cliente al confirmar (RN-05): si el cliente
      cambia de zona, el pedido sigue en el reparto en que se confirmó.
    - `total` lo calcula el servidor (RN-08) como suma de los subtotales.
    - Un solo pedido no cancelado por cliente y fecha de entrega (RN-04).
    - Cliente, zona y usuario están protegidos: no se borran si tienen pedidos (RN-09).
    """

    numero = models.CharField("número", max_length=20, unique=True, editable=False)
    cliente = models.ForeignKey(
        "clientes.Cliente", on_delete=models.PROTECT, related_name="pedidos"
    )
    zona = models.ForeignKey(
        "clientes.Zona",
        on_delete=models.PROTECT,
        related_name="pedidos",
        help_text="Copia de la zona del cliente al confirmar.",
    )
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="pedidos_creados",
        verbose_name="creado por",
    )
    fecha_entrega = models.DateField("fecha de entrega")
    estado = models.CharField(
        max_length=20, choices=EstadoPedido.choices, default=EstadoPedido.CONFIRMADO
    )
    total = models.DecimalField(
        max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )
    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"
        ordering = ["-fecha_entrega", "-id"]
        # El índice por cliente lo crea la FK (cliente_id); este cubre el filtro del panel.
        indexes = [
            models.Index(fields=["fecha_entrega", "estado"], name="pedido_fecha_estado_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(numero__regex=r"^[A-Z]+-[0-9]+$"),
                name="pedido_numero_con_prefijo",
                violation_error_message="El número de pedido tiene que ser como A-1001.",
            ),
            models.CheckConstraint(
                condition=Q(estado__in=EstadoPedido.values),
                name="pedido_estado_valido",
                violation_error_message="El estado del pedido no es válido.",
            ),
            models.CheckConstraint(
                condition=Q(total__gte=0),
                name="pedido_total_no_negativo",
                violation_error_message="El total no puede ser negativo.",
            ),
            models.UniqueConstraint(
                fields=["cliente", "fecha_entrega"],
                condition=~Q(estado=EstadoPedido.CANCELADO),
                name="pedido_uno_activo_por_cliente_y_fecha",
                violation_error_message=(
                    "El cliente ya tiene un pedido para esa fecha de entrega."
                ),
            ),
        ]

    def __str__(self):
        return f"{self.numero} · {self.cliente.nombre_fantasia}"


class ItemPedido(TimeStampedModel):
    """Un producto de un pedido.

    - `precio_unitario` es una copia del precio de la lista al confirmar (RN-05).
    - `subtotal` = cantidad × precio unitario (RN-08); la base lo verifica.
    - Cantidad entera de 1 a 999 y un producto una sola vez por pedido (RN-07).
    - El producto está protegido: uno inactivo sigue en los pedidos que lo tienen (RN-09).
    """

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="items")
    producto = models.ForeignKey(
        "catalogo.Producto", on_delete=models.PROTECT, related_name="items_pedido"
    )
    cantidad = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(CANTIDAD_MINIMA), MaxValueValidator(CANTIDAD_MAXIMA)]
    )
    precio_unitario = models.DecimalField("precio unitario", max_digits=12, decimal_places=2)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = "ítem de pedido"
        verbose_name_plural = "ítems de pedido"
        ordering = ["pedido", "producto__nombre", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["pedido", "producto"],
                name="item_producto_unico_por_pedido",
                violation_error_message="El producto ya está en el pedido.",
            ),
            models.CheckConstraint(
                condition=Q(cantidad__gte=CANTIDAD_MINIMA, cantidad__lte=CANTIDAD_MAXIMA),
                name="item_cantidad_entre_1_y_999",
                violation_error_message="La cantidad tiene que estar entre 1 y 999.",
            ),
            models.CheckConstraint(
                condition=Q(precio_unitario__gt=0),
                name="item_precio_unitario_mayor_a_cero",
                violation_error_message="El precio unitario tiene que ser mayor a 0.",
            ),
            models.CheckConstraint(
                condition=Q(subtotal=F("cantidad") * F("precio_unitario")),
                name="item_subtotal_igual_cantidad_por_precio",
                violation_error_message="El subtotal tiene que ser cantidad × precio unitario.",
            ),
        ]

    def __str__(self):
        return f"{self.cantidad} × {self.producto}"


class HistorialEstado(TimeStampedModel):
    """Un cambio de estado de un pedido, con quién y cuándo (RN-10).

    - En el alta `estado_anterior` es nulo y `estado_nuevo` es CONFIRMADO.
    - Después, solo se guardan las transiciones del diagrama (`TRANSICIONES`).
    - `motivo` es obligatorio para la cancelación después del corte (RN-11); eso lo
      controla services.py.
    """

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="historial")
    # Nulo (y no "") en el alta: así la restricción distingue "sin estado anterior".
    estado_anterior = models.CharField(  # noqa: DJ001
        "estado anterior", max_length=20, choices=EstadoPedido.choices, null=True, blank=True
    )
    estado_nuevo = models.CharField("estado nuevo", max_length=20, choices=EstadoPedido.choices)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cambios_de_estado"
    )
    fecha = models.DateTimeField(default=timezone.now)
    motivo = models.TextField(blank=True)

    class Meta:
        verbose_name = "cambio de estado"
        verbose_name_plural = "historial de estados"
        ordering = ["pedido", "fecha", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(estado_anterior__isnull=True, estado_nuevo=EstadoPedido.CONFIRMADO)
                    | _transicion_permitida()
                ),
                name="historial_transicion_permitida",
                violation_error_message="La transición de estado no está permitida.",
            ),
        ]

    def __str__(self):
        anterior = self.estado_anterior or "alta"
        return f"{self.pedido.numero}: {anterior} → {self.estado_nuevo}"


class ModificacionPedido(TimeStampedModel):
    """Una modificación de los ítems de un pedido: quién, cuándo y qué cambió (HU-12).

    HistorialEstado registra solo cambios de estado; modificar los ítems no cambia el
    estado, así que va acá. `cambios` es una lista con un elemento por producto cuya
    cantidad cambió: {"producto": id, "nombre": str, "antes": n, "despues": n}; un
    producto nuevo tiene `antes` 0 y uno que se sacó tiene `despues` 0. La arma
    services.modificar_pedido.
    """

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="modificaciones")
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="modificaciones_de_pedidos"
    )
    fecha = models.DateTimeField(default=timezone.now)
    total_anterior = models.DecimalField("total anterior", max_digits=12, decimal_places=2)
    total_nuevo = models.DecimalField("total nuevo", max_digits=12, decimal_places=2)
    cambios = models.JSONField(default=list)

    class Meta:
        verbose_name = "modificación de pedido"
        verbose_name_plural = "modificaciones de pedidos"
        ordering = ["pedido", "fecha", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(total_anterior__gte=0, total_nuevo__gte=0),
                name="modificacion_totales_no_negativos",
                violation_error_message="Los totales no pueden ser negativos.",
            ),
        ]

    def __str__(self):
        return f"{self.pedido.numero}: modificado el {self.fecha:%d/%m/%Y %H:%M}"


class ContadorPedidos(models.Model):
    """Último número usado por prefijo (RN-14).

    services.siguiente_numero_pedido() bloquea la fila con select_for_update dentro de la
    transacción del pedido: dos confirmaciones simultáneas esperan en fila y nunca toman
    el mismo número. Si la transacción se revierte, el incremento también, así que la
    numeración no deja huecos.
    """

    prefijo = models.CharField(max_length=5, unique=True)
    ultimo = models.PositiveIntegerField("último número")

    class Meta:
        verbose_name = "contador de pedidos"
        verbose_name_plural = "contadores de pedidos"
        constraints = [
            models.CheckConstraint(
                condition=Q(prefijo__regex=r"^[A-Z]+$"),
                name="contador_prefijo_en_mayusculas",
            ),
        ]

    def __str__(self):
        return f"{self.prefijo}: {self.ultimo}"
