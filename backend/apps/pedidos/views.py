"""Vistas de la API de pedidos: validan permisos y delegan en services/selectors.

Acá no va lógica de negocio.
"""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.usuarios.models import Rol
from core.pagination import PaginacionEstandar
from core.permissions import IsAdmin, IsCliente, IsOperador

from . import esquema, selectors, services
from .models import Pedido
from .serializers import (
    CambiarEstadoMasivoSerializer,
    CambiarEstadoSerializer,
    CancelarPedidoSerializer,
    ConsolidadoSerializer,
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


# La documentación de cada endpoint (Swagger) está en esquema.py.
@extend_schema_view(**esquema.PEDIDOS)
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

    @action(detail=False, methods=["get"], url_path="proxima-entrega", pagination_class=None)
    def proxima_entrega(self, request):
        entrada = ProximaEntregaFiltroSerializer(
            data=request.query_params.dict(), context={"es_staff": self._es_staff()}
        )
        entrada.is_valid(raise_exception=True)
        entrega = services.proxima_entrega(self._cliente_del_pedido(entrada.validated_data))
        return Response(ProximaEntregaSerializer(entrega).data)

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

    @action(detail=True, methods=["put"], url_path="items")
    def items(self, request, pk=None):
        entrada = ModificarPedidoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        pedido = get_object_or_404(selectors.pedidos_visibles(request.user), pk=pk)
        services.modificar_pedido(pedido, entrada.validated_data["items"], request.user)
        pedido = selectors.pedidos_con_detalle(request.user).get(pk=pedido.pk)
        return Response(self._detalle(pedido))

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
