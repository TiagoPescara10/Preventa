"""Vistas de la API de pedidos: validan permisos y delegan en services/selectors.

Acá no va lógica de negocio.
"""

from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.response import Response

from core.permissions import IsCliente

from . import selectors, services
from .serializers import CrearPedidoSerializer, PedidoSerializer


@extend_schema_view(
    create=extend_schema(
        request=CrearPedidoSerializer,
        responses={201: PedidoSerializer},
        description=(
            "Confirma un pedido del comercio del usuario CLIENTE (HU-09). Las reglas "
            "rechazadas responden {codigo, detalle} y, si el problema es de un ítem, "
            "`item` con el id del producto: 400 (RN-01, RN-05, RN-06, RN-07, RN-09 de un "
            "producto), 403 (RN-09 comercio o lista inactivos), 409 (RN-02 zona sin "
            "días, RN-04 ya hay pedido para esa fecha)."
        ),
    ),
)
class PedidoViewSet(viewsets.GenericViewSet):
    """Pedidos. Por ahora solo el alta del CLIENTE para su propio comercio.

    ADMIN y OPERADOR crean pedidos a nombre de un cliente en HU-11 (#68); hasta entonces
    reciben 403.
    """

    permission_classes = [IsCliente]
    serializer_class = PedidoSerializer
    http_method_names = ["post", "options"]

    def create(self, request):
        entrada = CrearPedidoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        pedido = services.crear_pedido(
            cliente=request.user.cliente,
            items=entrada.validated_data["items"],
            creado_por=request.user,
            observaciones=entrada.validated_data["observaciones"],
        )
        pedido = selectors.pedido_con_detalle(pedido.pk)
        return Response(PedidoSerializer(pedido).data, status=status.HTTP_201_CREATED)
