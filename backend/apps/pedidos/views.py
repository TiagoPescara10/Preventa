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
    CrearPedidoDocSerializer,
    CrearPedidoSerializer,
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
    """Pedidos: listado y detalle (HU-10) y alta (HU-09 y HU-11).

    Ver: los tres roles; el CLIENTE solo los de su comercio (RN-12). Crear: los tres
    roles; el CLIENTE para su comercio, ADMIN y OPERADOR a nombre de un comercio.
    """

    serializer_class = PedidoSerializer
    # Solo para el esquema de la API (tipo del id): las consultas van por selectors,
    # que filtran por rol (RN-12).
    queryset = Pedido.objects.none()
    pagination_class = PaginacionEstandar
    http_method_names = ["get", "post", "head", "options"]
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

    def _detalle(self, pedido):
        return PedidoSerializer(pedido, context={"ahora": timezone.now()}).data
