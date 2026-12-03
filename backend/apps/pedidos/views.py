"""Vistas de la API de pedidos: validan permisos y delegan en services/selectors.

Acá no va lógica de negocio.
"""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.usuarios.models import Rol
from core.pagination import PaginacionEstandar
from core.permissions import IsAdmin, IsCliente, IsOperador

from . import selectors, services
from .models import Pedido
from .serializers import (
    CambiarEstadoMasivoSerializer,
    CambiarEstadoSerializer,
    CancelarPedidoSerializer,
    ConsolidadoSerializer,
    CrearPedidoDocSerializer,
    CrearPedidoSerializer,
    FechaZonaFiltroSerializer,
    ModificarPedidoSerializer,
    PanelFiltroSerializer,
    PanelSerializer,
    PedidoFiltroSerializer,
    PedidoResumenSerializer,
    PedidoSerializer,
    ProximaEntregaFiltroSerializer,
    ProximaEntregaSerializer,
)


@extend_schema_view(
    list=extend_schema(
        parameters=[PedidoFiltroSerializer],
        responses=PedidoResumenSerializer(many=True),
        description=(
            "Pedidos del más nuevo al más viejo (RN-12: el CLIENTE ve solo los de su "
            "comercio). `zona`, `cliente` y `search` son solo para ADMIN y OPERADOR; si "
            "los manda un CLIENTE, se ignoran."
        ),
    ),
    retrieve=extend_schema(
        responses=PedidoSerializer,
        description=(
            "Detalle con ítems, historial de estados, corte y si todavía se puede "
            "modificar (RN-03). Un pedido de otro comercio responde 404 (RN-12)."
        ),
    ),
    create=extend_schema(
        request=CrearPedidoDocSerializer,
        responses={201: PedidoSerializer},
        description=(
            "Confirma un pedido. El CLIENTE pide para su comercio (HU-09; un `cliente` que "
            "mande se ignora). ADMIN y OPERADOR piden a nombre de un comercio y `cliente` "
            "es obligatorio (HU-11); el pedido registra quién lo cargó. Las reglas "
            "rechazadas responden {codigo, detalle} y, si el problema es de un ítem, "
            "`item` con el id del producto: 400 (RN-01, RN-05, RN-06, RN-07, RN-09 de un "
            "producto), 403 (RN-09 comercio o lista inactivos), 409 (RN-02 zona sin "
            "días, RN-04 ya hay pedido para esa fecha)."
        ),
    ),
)
class PedidoViewSet(viewsets.GenericViewSet):
    """Pedidos: listado y detalle (HU-10), alta (HU-09 y HU-11), cambio de estado (HU-13),
    modificación y cancelación (HU-12 y HU-14), panel del día (HU-15) y consolidado de
    armado (HU-16); los dos últimos, solo ADMIN y OPERADOR.

    Ver: los tres roles; el CLIENTE solo los de su comercio (RN-12). Crear: los tres
    roles; el CLIENTE para su comercio, ADMIN y OPERADOR a nombre de un comercio.
    Cambiar el estado: solo ADMIN y OPERADOR (RN-10). Modificar y cancelar: los tres
    roles, el CLIENTE solo los suyos (un pedido ajeno da 404); las reglas de corte, rol
    y motivo (RN-03 y RN-11) las aplica el servicio.
    """

    serializer_class = PedidoSerializer
    # Solo para el esquema de la API (tipo del id): las consultas van por selectors,
    # que filtran por rol (RN-12).
    queryset = Pedido.objects.none()
    pagination_class = PaginacionEstandar
    http_method_names = ["get", "post", "put", "head", "options"]
    permission_classes = [IsAdmin | IsOperador | IsCliente]

    def _cliente_del_pedido(self, datos):
        """El comercio del pedido: el elegido (ADMIN y OPERADOR) o el propio (CLIENTE)."""
        if self._es_staff():
            return datos["cliente"]
        return self.request.user.cliente

    def _es_staff(self) -> bool:
        return self.request.user.rol != Rol.CLIENTE

    def list(self, request):
        filtros = PedidoFiltroSerializer(
            data=request.query_params.dict(),
            context={"es_staff": request.user.rol != Rol.CLIENTE},
        )
        filtros.is_valid(raise_exception=True)
        f = filtros.validated_data
        pedidos = selectors.listar_pedidos(
            request.user,
            estado=f.get("estado"),
            fecha_desde=f.get("fecha_desde"),
            fecha_hasta=f.get("fecha_hasta"),
            zona_id=f.get("zona"),
            cliente_id=f.get("cliente"),
            busqueda=f.get("search"),
        )
        page = self.paginate_queryset(pedidos)
        return self.get_paginated_response(PedidoResumenSerializer(page, many=True).data)

    def retrieve(self, request, pk=None):
        # RN-12: el queryset ya está filtrado por rol, así un pedido ajeno da 404.
        pedido = get_object_or_404(selectors.pedidos_con_detalle(request.user), pk=pk)
        return Response(self._detalle(pedido))

    def create(self, request):
        entrada = CrearPedidoSerializer(data=request.data, context={"es_staff": self._es_staff()})
        entrada.is_valid(raise_exception=True)
        pedido = services.crear_pedido(
            cliente=self._cliente_del_pedido(entrada.validated_data),
            items=entrada.validated_data["items"],
            creado_por=request.user,
            observaciones=entrada.validated_data["observaciones"],
        )
        pedido = selectors.pedidos_con_detalle(request.user).get(pk=pedido.pk)
        return Response(self._detalle(pedido), status=status.HTTP_201_CREATED)

    @extend_schema(
        parameters=[ProximaEntregaFiltroSerializer(context={"es_staff": True})],
        responses=ProximaEntregaSerializer,
        description=(
            "Para un pedido confirmado ahora: fecha de entrega y corte (RN-02), mínimo de "
            "la zona (RN-01) y el pedido que el comercio ya tiene para esa fecha, si lo hay "
            "(RN-04). El CLIENTE la pide para su comercio; ADMIN y OPERADOR mandan "
            "`?cliente=` (obligatorio). 403 si el comercio o su lista están inactivos "
            "(RN-09); 409 si la zona no tiene días de reparto."
        ),
    )
    @action(detail=False, methods=["get"], url_path="proxima-entrega", pagination_class=None)
    def proxima_entrega(self, request):
        entrada = ProximaEntregaFiltroSerializer(
            data=request.query_params.dict(), context={"es_staff": self._es_staff()}
        )
        entrada.is_valid(raise_exception=True)
        entrega = services.proxima_entrega(self._cliente_del_pedido(entrada.validated_data))
        return Response(ProximaEntregaSerializer(entrega).data)

    @extend_schema(
        parameters=[PanelFiltroSerializer],
        responses=PanelSerializer,
        description=(
            "Panel de pedidos del día (HU-15), solo ADMIN y OPERADOR. Para una fecha de "
            "entrega (por defecto, el próximo reparto: ver `fecha`), y opcionalmente una zona "
            "y un estado: cantidad de pedidos, monto total y bultos a preparar (sin "
            "CANCELADO ni NO_ENTREGADO), cantidad por estado y los comercios activos de la "
            "zona que todavía no pidieron para esa fecha. La tabla de pedidos es el listado "
            "con `?fecha_desde=<fecha>&fecha_hasta=<fecha>&zona=&estado=`."
        ),
    )
    @action(
        detail=False,
        methods=["get"],
        url_path="panel",
        permission_classes=[IsAdmin | IsOperador],
        pagination_class=None,
    )
    def panel(self, request):
        filtros = PanelFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        f = filtros.validated_data
        fecha = self._fecha_o_proximo_reparto(f)
        panel = selectors.panel_de_pedidos(
            fecha=fecha, zona_id=f.get("zona"), estado=f.get("estado")
        )
        return Response(PanelSerializer(panel).data)

    @extend_schema(
        parameters=[FechaZonaFiltroSerializer],
        responses=ConsolidadoSerializer,
        description=(
            "Consolidado de armado (HU-16, RN-13), solo ADMIN y OPERADOR. Para una fecha de "
            "entrega (por defecto, el próximo reparto, igual que el panel), la suma de las "
            "cantidades de cada producto de los pedidos CONFIRMADO y EN_PREPARACION, en una "
            "hoja por zona: con `zona`, esa sola (aunque esté vacía); sin zona, una por cada "
            "zona con pedidos. Las filas van por categoría y nombre, como se recorre el "
            "depósito. Incluye la cantidad de pedidos y el total de bultos por hoja y en total."
        ),
    )
    @action(
        detail=False,
        methods=["get"],
        url_path="consolidado",
        permission_classes=[IsAdmin | IsOperador],
        pagination_class=None,
    )
    def consolidado(self, request):
        filtros = FechaZonaFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        f = filtros.validated_data
        consolidado = selectors.consolidado_de_armado(
            fecha=self._fecha_o_proximo_reparto(f), zona_id=f.get("zona")
        )
        return Response(ConsolidadoSerializer(consolidado).data)

    def _fecha_o_proximo_reparto(self, filtros):
        """La fecha pedida o, si no se mandó, el próximo reparto (panel y consolidado)."""
        return filtros.get("fecha") or selectors.fecha_del_panel(
            timezone.now(), filtros.get("zona")
        )

    @extend_schema(
        request=CambiarEstadoSerializer,
        responses=PedidoSerializer,
        description=(
            "Pasa el pedido a `estado` y lo registra en el historial con el usuario, la "
            "fecha y el `motivo` (opcional). Solo ADMIN y OPERADOR. CONFIRMADO → "
            "EN_PREPARACION → DESPACHADO → ENTREGADO o NO_ENTREGADO; NO_ENTREGADO devuelve "
            "el stock (RN-06). Una transición que no está en el diagrama, o al mismo estado, "
            "responde 409 RN-10 con `estado_actual` y `permitidos`. Las cancelaciones no van "
            "por acá (400 RN-10): se hacen con «Cancelar pedido» (`POST "
            "/api/v1/pedidos/{id}/cancelar/`), que aplica el corte, el rol y el motivo "
            "(RN-03 y RN-11)."
        ),
    )
    @action(
        detail=True,
        methods=["post"],
        url_path="estado",
        permission_classes=[IsAdmin | IsOperador],
    )
    def estado(self, request, pk=None):
        entrada = CambiarEstadoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        pedido = get_object_or_404(selectors.pedidos_visibles(request.user), pk=pk)
        services.cambiar_estado(
            pedido,
            entrada.validated_data["estado"],
            request.user,
            motivo=entrada.validated_data["motivo"],
        )
        pedido = selectors.pedidos_con_detalle(request.user).get(pk=pedido.pk)
        return Response(self._detalle(pedido))

    @extend_schema(
        request=CambiarEstadoMasivoSerializer,
        responses=PedidoResumenSerializer(many=True),
        description=(
            "Pasa varios pedidos a `estado` a la vez: todos o ninguno. Mismas reglas que el "
            "cambio de un pedido. Si alguno no puede, responde 409 RN-10 con `pedidos`: la "
            "lista de todos los que fallan (id, numero, estado_actual y permitidos), y no "
            "cambia ninguno. Ids inexistentes, repetidos o más de 200: 400."
        ),
    )
    @action(
        detail=False,
        methods=["post"],
        url_path="estado-masivo",
        permission_classes=[IsAdmin | IsOperador],
        pagination_class=None,
    )
    def estado_masivo(self, request):
        entrada = CambiarEstadoMasivoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        ids = entrada.validated_data["ids"]
        services.cambiar_estado_masivo(ids, entrada.validated_data["estado"], request.user)
        pedidos = selectors.listar_pedidos(request.user).filter(pk__in=ids)
        return Response(PedidoResumenSerializer(pedidos, many=True).data)

    @extend_schema(
        request=ModificarPedidoSerializer,
        responses=PedidoSerializer,
        description=(
            "Reemplaza los ítems del pedido. Solo CONFIRMADO y antes del corte, para los "
            "tres roles; el CLIENTE solo los suyos (RN-03: si no, 409). Los ítems sin "
            "cambios conservan su precio y los nuevos o con otra cantidad toman el vigente "
            "(RN-05); el stock se ajusta por la diferencia (RN-06) y el total tiene que "
            "llegar al mínimo de la zona (RN-01). Mismos errores que al crear: 400 (RN-01, "
            "RN-05, RN-06, RN-07, RN-09 de un producto, con `item`), 403 (RN-09 comercio o "
            "lista inactivos). La modificación queda en `modificaciones`."
        ),
    )
    @action(detail=True, methods=["put"], url_path="items")
    def items(self, request, pk=None):
        entrada = ModificarPedidoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        pedido = get_object_or_404(selectors.pedidos_visibles(request.user), pk=pk)
        services.modificar_pedido(pedido, entrada.validated_data["items"], request.user)
        pedido = selectors.pedidos_con_detalle(request.user).get(pk=pedido.pk)
        return Response(self._detalle(pedido))

    @extend_schema(
        request=CancelarPedidoSerializer,
        responses=PedidoSerializer,
        description=(
            "Cancela el pedido, devuelve el stock (RN-06) y deja el `motivo` en el "
            "historial. CONFIRMADO y antes del corte: los tres roles (el CLIENTE los suyos), "
            "motivo opcional (RN-03). Pasado el corte, o EN_PREPARACION: solo ADMIN y con "
            "motivo (RN-11): el CLIENTE recibe 409 RN-03, el OPERADOR 403 RN-11 y sin "
            "motivo es 400 RN-11. DESPACHADO o un estado final: 409 RN-10 con "
            "`estado_actual` y `permitidos`."
        ),
    )
    @action(detail=True, methods=["post"], url_path="cancelar")
    def cancelar(self, request, pk=None):
        entrada = CancelarPedidoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        pedido = get_object_or_404(selectors.pedidos_visibles(request.user), pk=pk)
        services.cancelar_pedido(pedido, request.user, motivo=entrada.validated_data["motivo"])
        pedido = selectors.pedidos_con_detalle(request.user).get(pk=pedido.pk)
        return Response(self._detalle(pedido))

    def _detalle(self, pedido):
        return PedidoSerializer(
            pedido, context={"ahora": timezone.now(), "usuario": self.request.user}
        ).data
