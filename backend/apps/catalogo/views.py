"""Vistas de la API de catalogo: validan permisos y delegan en services/selectors.

Acá no va lógica de negocio.
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.permissions import IsAdmin, IsOperador, SoloLectura

from . import selectors, services
from .serializers import (
    CategoriaEscrituraSerializer,
    CategoriaFiltroSerializer,
    CategoriaSerializer,
    ProductoEscrituraSerializer,
    ProductoFiltroSerializer,
    ProductoSerializer,
    StockSerializer,
)


@extend_schema_view(
    list=extend_schema(parameters=[CategoriaFiltroSerializer]),
    create=extend_schema(
        request=CategoriaEscrituraSerializer, responses={201: CategoriaSerializer}
    ),
    partial_update=extend_schema(request=CategoriaEscrituraSerializer),
    desactivar=extend_schema(request=None),
    activar=extend_schema(request=None),
)
class CategoriaViewSet(viewsets.GenericViewSet):
    """Categorías de productos: listar, crear, detalle, editar, activar/desactivar.

    Escritura solo ADMIN; lectura ADMIN y OPERADOR. Sin DELETE: se desactivan (RN-09).
    """

    permission_classes = [IsAdmin | (IsOperador & SoloLectura)]
    serializer_class = CategoriaSerializer
    queryset = selectors.listar_categorias()
    pagination_class = None  # Son pocas y se usan en selectores y filtros.
    http_method_names = ["get", "post", "patch", "head", "options"]

    def list(self, request):
        filtros = CategoriaFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        categorias = selectors.listar_categorias(activo=filtros.validated_data.get("activo"))
        return Response(CategoriaSerializer(categorias, many=True).data)

    def create(self, request):
        entrada = CategoriaEscrituraSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        categoria = services.crear_categoria(**entrada.validated_data)
        return Response(CategoriaSerializer(categoria).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        return Response(CategoriaSerializer(self._get_categoria(pk)).data)

    def partial_update(self, request, pk=None):
        categoria = self._get_categoria(pk)
        entrada = CategoriaEscrituraSerializer(
            data=request.data, partial=True, context={"categoria": categoria}
        )
        entrada.is_valid(raise_exception=True)
        categoria = services.editar_categoria(categoria=categoria, **entrada.validated_data)
        return Response(CategoriaSerializer(categoria).data)

    @action(detail=True, methods=["post"])
    def desactivar(self, request, pk=None):
        categoria = services.desactivar_categoria(categoria=self._get_categoria(pk))
        return Response(CategoriaSerializer(categoria).data)

    @action(detail=True, methods=["post"])
    def activar(self, request, pk=None):
        categoria = services.activar_categoria(categoria=self._get_categoria(pk))
        return Response(CategoriaSerializer(categoria).data)

    def _get_categoria(self, pk):
        return get_object_or_404(selectors.listar_categorias(), pk=pk)


@extend_schema_view(
    list=extend_schema(parameters=[ProductoFiltroSerializer]),
    create=extend_schema(request=ProductoEscrituraSerializer, responses={201: ProductoSerializer}),
    partial_update=extend_schema(request=ProductoEscrituraSerializer),
    stock=extend_schema(request=StockSerializer),
    desactivar=extend_schema(request=None),
    activar=extend_schema(request=None),
)
class ProductoViewSet(viewsets.GenericViewSet):
    """Productos: listar, crear, detalle, editar, actualizar stock, activar/desactivar.

    ABM solo ADMIN; OPERADOR solo lectura, pero sí actualiza el stock. El CLIENTE no
    entra acá: ve los productos por el catálogo (HU-08). Sin DELETE (RN-09).
    """

    permission_classes = [IsAdmin | (IsOperador & SoloLectura)]
    serializer_class = ProductoSerializer
    queryset = selectors.listar_productos()
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action == "stock":
            return [(IsAdmin | IsOperador)()]
        return super().get_permissions()

    def list(self, request):
        filtros = ProductoFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        f = filtros.validated_data
        productos = selectors.listar_productos(
            busqueda=f.get("search"), categoria_id=f.get("categoria"), activo=f.get("activo")
        )
        page = self.paginate_queryset(productos)
        return self.get_paginated_response(ProductoSerializer(page, many=True).data)

    def create(self, request):
        entrada = ProductoEscrituraSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        producto = services.crear_producto(**entrada.validated_data)
        return Response(ProductoSerializer(producto).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        return Response(ProductoSerializer(self._get_producto(pk)).data)

    def partial_update(self, request, pk=None):
        producto = self._get_producto(pk)
        entrada = ProductoEscrituraSerializer(
            data=request.data, partial=True, context={"producto": producto}
        )
        entrada.is_valid(raise_exception=True)
        producto = services.editar_producto(producto=producto, **entrada.validated_data)
        return Response(ProductoSerializer(producto).data)

    @action(detail=True, methods=["post"])
    def stock(self, request, pk=None):
        producto = self._get_producto(pk)
        entrada = StockSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        producto = services.actualizar_stock(producto=producto, **entrada.validated_data)
        return Response(ProductoSerializer(producto).data)

    @action(detail=True, methods=["post"])
    def desactivar(self, request, pk=None):
        producto = services.desactivar_producto(producto=self._get_producto(pk))
        return Response(ProductoSerializer(producto).data)

    @action(detail=True, methods=["post"])
    def activar(self, request, pk=None):
        producto = services.activar_producto(producto=self._get_producto(pk))
        return Response(ProductoSerializer(producto).data)

    def _get_producto(self, pk):
        return get_object_or_404(selectors.listar_productos(), pk=pk)
