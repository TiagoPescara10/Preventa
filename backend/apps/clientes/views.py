"""Vistas de la API de clientes: validan permisos y delegan en services/selectors.

Acá no va lógica de negocio.
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.permissions import IsAdmin, IsOperador, SoloLectura

from . import selectors, services
from .permissions import ClienteVeSoloElSuyo
from .serializers import (
    ClienteEscrituraSerializer,
    ClienteFiltroSerializer,
    ClienteSerializer,
    ZonaEscrituraSerializer,
    ZonaFiltroSerializer,
    ZonaSerializer,
)


@extend_schema_view(
    list=extend_schema(parameters=[ZonaFiltroSerializer]),
    create=extend_schema(request=ZonaEscrituraSerializer, responses={201: ZonaSerializer}),
    partial_update=extend_schema(request=ZonaEscrituraSerializer),
    desactivar=extend_schema(request=None),
    activar=extend_schema(request=None),
)
class ZonaViewSet(viewsets.GenericViewSet):
    """Zonas de reparto: listar, crear, detalle, editar, activar/desactivar.

    Escritura solo ADMIN; lectura ADMIN y OPERADOR (el panel filtra por zona).
    Sin DELETE: las zonas se desactivan (RN-09).
    """

    permission_classes = [IsAdmin | (IsOperador & SoloLectura)]
    serializer_class = ZonaSerializer
    queryset = selectors.listar_zonas()
    pagination_class = None  # Son pocas (decenas a lo sumo) y se usan en selectores.
    http_method_names = ["get", "post", "patch", "head", "options"]

    def list(self, request):
        filtros = ZonaFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        zonas = selectors.listar_zonas(activo=filtros.validated_data.get("activo"))
        return Response(ZonaSerializer(zonas, many=True).data)

    def create(self, request):
        entrada = ZonaEscrituraSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        zona = services.crear_zona(**entrada.validated_data)
        return Response(ZonaSerializer(zona).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        return Response(ZonaSerializer(self._get_zona(pk)).data)

    def partial_update(self, request, pk=None):
        zona = self._get_zona(pk)
        entrada = ZonaEscrituraSerializer(data=request.data, partial=True, context={"zona": zona})
        entrada.is_valid(raise_exception=True)
        zona = services.editar_zona(zona=zona, **entrada.validated_data)
        return Response(ZonaSerializer(zona).data)

    @action(detail=True, methods=["post"])
    def desactivar(self, request, pk=None):
        zona = services.desactivar_zona(zona=self._get_zona(pk))
        return Response(ZonaSerializer(zona).data)

    @action(detail=True, methods=["post"])
    def activar(self, request, pk=None):
        zona = services.activar_zona(zona=self._get_zona(pk))
        return Response(ZonaSerializer(zona).data)

    def _get_zona(self, pk):
        return get_object_or_404(selectors.listar_zonas(), pk=pk)


@extend_schema_view(
    list=extend_schema(parameters=[ClienteFiltroSerializer]),
    create=extend_schema(request=ClienteEscrituraSerializer, responses={201: ClienteSerializer}),
    partial_update=extend_schema(request=ClienteEscrituraSerializer),
    desactivar=extend_schema(request=None),
    activar=extend_schema(request=None),
)
class ClienteViewSet(viewsets.GenericViewSet):
    """Clientes (comercios): listar, crear, detalle, editar, activar/desactivar.

    Escritura solo ADMIN; OPERADOR solo lectura; un CLIENTE solo ve el detalle de su
    comercio y uno ajeno le da 404 (RN-12). Sin DELETE: se desactivan (RN-09).
    """

    permission_classes = [IsAdmin | (IsOperador & SoloLectura) | ClienteVeSoloElSuyo]
    serializer_class = ClienteSerializer
    queryset = selectors.listar_clientes()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def list(self, request):
        filtros = ClienteFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        f = filtros.validated_data
        clientes = selectors.listar_clientes(
            busqueda=f.get("search"),
            zona_id=f.get("zona"),
            lista_precios_id=f.get("lista_precios"),
            activo=f.get("activo"),
        )
        page = self.paginate_queryset(clientes)
        return self.get_paginated_response(ClienteSerializer(page, many=True).data)

    def create(self, request):
        entrada = ClienteEscrituraSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        cliente = services.crear_cliente(**entrada.validated_data)
        return Response(ClienteSerializer(cliente).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        return Response(ClienteSerializer(self._get_cliente(pk)).data)

    def partial_update(self, request, pk=None):
        cliente = self._get_cliente(pk)
        entrada = ClienteEscrituraSerializer(
            data=request.data, partial=True, context={"cliente": cliente}
        )
        entrada.is_valid(raise_exception=True)
        cliente = services.editar_cliente(cliente=cliente, **entrada.validated_data)
        return Response(ClienteSerializer(cliente).data)

    @action(detail=True, methods=["post"])
    def desactivar(self, request, pk=None):
        cliente = services.desactivar_cliente(cliente=self._get_cliente(pk))
        return Response(ClienteSerializer(cliente).data)

    @action(detail=True, methods=["post"])
    def activar(self, request, pk=None):
        cliente = services.activar_cliente(cliente=self._get_cliente(pk))
        return Response(ClienteSerializer(cliente).data)

    def _get_cliente(self, pk):
        # RN-12: un CLIENTE solo encuentra su comercio; cualquier otro da 404.
        return get_object_or_404(selectors.clientes_visibles_para(self.request.user), pk=pk)
