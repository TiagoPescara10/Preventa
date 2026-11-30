"""Vistas de la API de catalogo: validan permisos y delegan en services/selectors.

Acá no va lógica de negocio.
"""

from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view, inline_serializer
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.usuarios.models import Rol
from core.pagination import PaginacionEstandar
from core.permissions import IsAdmin, IsCliente, IsOperador, SoloLectura

from . import selectors, services
from .serializers import (
    CatalogoFiltroSerializer,
    CatalogoItemConStockSerializer,
    CatalogoItemSerializer,
    CategoriaEscrituraSerializer,
    CategoriaFiltroSerializer,
    CategoriaResumenSerializer,
    CategoriaSerializer,
    GuardarPreciosSerializer,
    ListaDelCatalogoSerializer,
    ListaPreciosEscrituraSerializer,
    ListaPreciosFiltroSerializer,
    ListaPreciosSerializer,
    PrecioDeListaSerializer,
    PreciosFiltroSerializer,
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


@extend_schema_view(
    list=extend_schema(parameters=[ListaPreciosFiltroSerializer]),
    create=extend_schema(
        request=ListaPreciosEscrituraSerializer, responses={201: ListaPreciosSerializer}
    ),
    partial_update=extend_schema(request=ListaPreciosEscrituraSerializer),
    desactivar=extend_schema(request=None),
    activar=extend_schema(request=None),
)
class ListaPreciosViewSet(viewsets.GenericViewSet):
    """Listas de precios y sus precios. Todo solo ADMIN.

    Listar, crear, detalle, editar, activar/desactivar (sin DELETE, RN-09), ver los
    precios de una lista (incluye los productos sin precio) y guardar varios precios a
    la vez en una sola transacción.
    """

    permission_classes = [IsAdmin]
    serializer_class = ListaPreciosSerializer
    queryset = selectors.listar_listas_precios()
    pagination_class = None  # Son pocas; los precios de una lista sí se paginan.
    http_method_names = ["get", "post", "patch", "head", "options"]

    def list(self, request):
        filtros = ListaPreciosFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        listas = selectors.listar_listas_precios(activo=filtros.validated_data.get("activo"))
        return Response(ListaPreciosSerializer(listas, many=True).data)

    def create(self, request):
        entrada = ListaPreciosEscrituraSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        lista = services.crear_lista_precios(**entrada.validated_data)
        return Response(ListaPreciosSerializer(lista).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        return Response(ListaPreciosSerializer(self._get_lista(pk)).data)

    def partial_update(self, request, pk=None):
        lista = self._get_lista(pk)
        entrada = ListaPreciosEscrituraSerializer(
            data=request.data, partial=True, context={"lista": lista}
        )
        entrada.is_valid(raise_exception=True)
        lista = services.editar_lista_precios(lista=lista, **entrada.validated_data)
        return Response(ListaPreciosSerializer(lista).data)

    @action(detail=True, methods=["post"])
    def desactivar(self, request, pk=None):
        lista = services.desactivar_lista_precios(lista=self._get_lista(pk))
        return Response(ListaPreciosSerializer(lista).data)

    @action(detail=True, methods=["post"])
    def activar(self, request, pk=None):
        lista = services.activar_lista_precios(lista=self._get_lista(pk))
        return Response(ListaPreciosSerializer(lista).data)

    @extend_schema(
        parameters=[PreciosFiltroSerializer], responses=PrecioDeListaSerializer(many=True)
    )
    @action(detail=True, methods=["get"], pagination_class=PaginacionEstandar)
    def precios(self, request, pk=None):
        """Productos con su precio en la lista (null si no lo tienen), paginado."""
        lista = self._get_lista(pk)
        filtros = PreciosFiltroSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        f = filtros.validated_data
        productos = selectors.precios_de_lista(
            lista, busqueda=f.get("search"), con_precio=f.get("con_precio")
        )
        page = self.paginate_queryset(productos)
        return self.get_paginated_response(PrecioDeListaSerializer(page, many=True).data)

    @extend_schema(
        request=GuardarPreciosSerializer,
        responses=inline_serializer(
            "PreciosGuardados",
            {"guardados": serializers.IntegerField(), "quitados": serializers.IntegerField()},
        ),
    )
    @precios.mapping.patch
    def guardar_precios(self, request, pk=None):
        """Carga, cambia o quita varios precios a la vez. Si un ítem falla, no se guarda
        ninguno y el 400 indica cuál (ver GuardarPreciosSerializer)."""
        lista = self._get_lista(pk)
        entrada = GuardarPreciosSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        guardados, quitados = services.guardar_precios(
            lista=lista,
            precios=[(i["producto"], i["precio"]) for i in entrada.validated_data["precios"]],
        )
        return Response({"guardados": guardados, "quitados": quitados})

    def _get_lista(self, pk):
        return get_object_or_404(selectors.listar_listas_precios(), pk=pk)


class CatalogoViewSet(viewsets.GenericViewSet):
    """Catálogo para armar pedidos (HU-08): productos que se pueden pedir con su precio.

    Lo ven los tres roles (solo lectura). El CLIENTE ve siempre la lista de su comercio
    y solo si hay stock; ADMIN y OPERADOR eligen la lista con `?lista=` (las opciones
    salen de /catalogo/listas/) y ven la cantidad en stock (RN-05, RN-12).
    """

    permission_classes = [(IsAdmin | IsOperador | IsCliente) & SoloLectura]
    serializer_class = CatalogoItemConStockSerializer
    queryset = selectors.listar_productos()
    pagination_class = PaginacionEstandar
    http_method_names = ["get", "head", "options"]

    @extend_schema(
        parameters=[CatalogoFiltroSerializer],
        responses=CatalogoItemConStockSerializer(many=True),
        description="Productos activos, de categoría activa y con precio en la lista. "
        "`stock_disponible` solo viene para ADMIN y OPERADOR; el CLIENTE recibe "
        "`hay_stock`.",
    )
    def list(self, request):
        f = self._filtros(request)
        lista = services.lista_del_catalogo(usuario=request.user, lista=f.get("lista"))
        productos = selectors.catalogo(
            lista,
            busqueda=f.get("search"),
            categoria_id=f.get("categoria"),
            solo_con_stock=f["con_stock"],
        )
        page = self.paginate_queryset(productos)
        # El CLIENTE ve solo si hay stock, no la cantidad.
        salida = CatalogoItemSerializer if self._es_cliente() else CatalogoItemConStockSerializer
        return self.get_paginated_response(salida(page, many=True).data)

    @extend_schema(
        parameters=[CatalogoFiltroSerializer(solo_lista=True)],
        responses=CategoriaResumenSerializer(many=True),
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def categorias(self, request):
        """Categorías con al menos un producto visible en el catálogo (para el filtro)."""
        f = self._filtros(request, solo_lista=True)
        lista = services.lista_del_catalogo(usuario=request.user, lista=f.get("lista"))
        categorias = selectors.categorias_del_catalogo(lista)
        return Response(CategoriaResumenSerializer(categorias, many=True).data)

    @extend_schema(responses=ListaDelCatalogoSerializer(many=True))
    @action(detail=False, methods=["get"], pagination_class=None)
    def listas(self, request):
        """Listas de precios para elegir con cuál ver el catálogo (solo ADMIN y OPERADOR).

        Es solo lectura: el ABM de listas (/listas-precios/) sigue siendo solo ADMIN.
        """
        return Response(
            ListaDelCatalogoSerializer(selectors.listar_listas_precios(), many=True).data
        )

    def get_permissions(self):
        if self.action == "listas":
            # El CLIENTE no elige lista: siempre ve la de su comercio.
            return [((IsAdmin | IsOperador) & SoloLectura)()]
        return super().get_permissions()

    def _es_cliente(self):
        return self.request.user.rol == Rol.CLIENTE

    def _filtros(self, request, solo_lista=False):
        filtros = CatalogoFiltroSerializer(
            data=request.query_params.dict(),
            context={"elige_lista": not self._es_cliente()},
            solo_lista=solo_lista,
        )
        filtros.is_valid(raise_exception=True)
        return filtros.validated_data
