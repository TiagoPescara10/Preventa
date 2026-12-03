"""Serializers de catalogo: validan formato y tipos de la entrada y arman la salida.

Acá no van reglas de negocio.
"""

from rest_framework import serializers

from . import selectors
from .models import STOCK_MAXIMO, Categoria, ListaPrecios, Producto
from .services import error_categoria_asignable

# --- categorías -----------------------------------------------------------------


class CategoriaSerializer(serializers.ModelSerializer):
    """Salida de los endpoints de categorías."""

    class Meta:
        model = Categoria
        fields = ["id", "nombre", "activo", "creado_en", "actualizado_en"]
        read_only_fields = fields


class CategoriaResumenSerializer(serializers.ModelSerializer):
    """Categoría dentro de un producto."""

    class Meta:
        model = Categoria
        fields = ["id", "nombre"]
        read_only_fields = fields


class CategoriaEscrituraSerializer(serializers.Serializer):
    """Body de alta y de edición (PATCH).

    Para editar, pasar la categoría en `context["categoria"]` así su propio nombre no
    cuenta como repetido.
    """

    nombre = serializers.CharField(max_length=100)

    def validate_nombre(self, value):
        nombre = value.strip()
        categoria = self.context.get("categoria")
        if selectors.nombre_de_categoria_en_uso(
            nombre, excluir_id=categoria.pk if categoria else None
        ):
            raise serializers.ValidationError("Ya existe una categoría con este nombre.")
        return nombre


class CategoriaFiltroSerializer(serializers.Serializer):
    """Query params del endpoint de listado."""

    activo = serializers.BooleanField(required=False, allow_null=True, default=None)


# --- productos ------------------------------------------------------------------


def _stock_field(**kwargs):
    return serializers.IntegerField(
        min_value=0,
        max_value=STOCK_MAXIMO,
        error_messages={
            "invalid": "El stock tiene que ser un número entero.",
            "min_value": "El stock no puede ser negativo.",
            "max_value": "El stock es demasiado grande.",
        },
        **kwargs,
    )


class ProductoSerializer(serializers.ModelSerializer):
    """Salida de los endpoints de productos."""

    categoria = CategoriaResumenSerializer(read_only=True)

    class Meta:
        model = Producto
        fields = [
            "id",
            "codigo",
            "nombre",
            "presentacion",
            "categoria",
            "stock_disponible",
            "activo",
            "creado_en",
            "actualizado_en",
        ]
        read_only_fields = fields


class ProductoEscrituraSerializer(serializers.Serializer):
    """Body de alta (con stock inicial opcional) y de edición (PATCH, sin stock).

    Para editar, pasar el producto en `context["producto"]` así su propio código no
    cuenta como repetido y puede conservar su categoría aunque esté inactiva. El stock
    de un producto existente se cambia con el endpoint de stock.
    """

    codigo = serializers.CharField(max_length=30)
    nombre = serializers.CharField(max_length=150)
    presentacion = serializers.CharField(max_length=100, help_text='Por ejemplo "Bulto x10".')
    categoria = serializers.PrimaryKeyRelatedField(
        queryset=Categoria.objects.all(),
        error_messages={"does_not_exist": "La categoría elegida no existe."},
    )
    stock_disponible = _stock_field(required=False, help_text="Solo al crear; por defecto 0.")

    def validate_codigo(self, value):
        codigo = value.strip()
        producto = self.context.get("producto")
        if selectors.codigo_en_uso(codigo, excluir_id=producto.pk if producto else None):
            raise serializers.ValidationError("Ya existe un producto con este código.")
        return codigo

    def validate_categoria(self, categoria):
        producto = self.context.get("producto")
        if producto and producto.categoria_id == categoria.pk:
            return categoria
        error = error_categoria_asignable(categoria)
        if error:
            raise serializers.ValidationError(error)
        return categoria

    def validate_stock_disponible(self, value):
        if self.context.get("producto"):
            raise serializers.ValidationError(
                "El stock se actualiza desde la acción de stock, no al editar el producto."
            )
        return value


class StockSerializer(serializers.Serializer):
    """Body del endpoint de stock: el nuevo valor absoluto."""

    stock_disponible = _stock_field()


class ProductoFiltroSerializer(serializers.Serializer):
    """Query params del endpoint de listado."""

    search = serializers.CharField(required=False, help_text="Busca en nombre o código")
    categoria = serializers.IntegerField(
        required=False, min_value=1, help_text="Id de la categoría"
    )
    activo = serializers.BooleanField(required=False, allow_null=True, default=None)


# --- listas de precios ----------------------------------------------------------


class ListaPreciosSerializer(serializers.ModelSerializer):
    """Salida de los endpoints de listas de precios."""

    class Meta:
        model = ListaPrecios
        fields = ["id", "nombre", "activo", "creado_en", "actualizado_en"]
        read_only_fields = fields


class ListaPreciosResumenSerializer(serializers.ModelSerializer):
    """Lista de precios dentro de otro recurso (cliente)."""

    class Meta:
        model = ListaPrecios
        fields = ["id", "nombre"]
        read_only_fields = fields


class ListaPreciosEscrituraSerializer(serializers.Serializer):
    """Body de alta y de edición (PATCH).

    Para editar, pasar la lista en `context["lista"]` así su propio nombre no cuenta
    como repetido.
    """

    nombre = serializers.CharField(max_length=100)

    def validate_nombre(self, value):
        nombre = value.strip()
        lista = self.context.get("lista")
        if selectors.nombre_de_lista_en_uso(nombre, excluir_id=lista.pk if lista else None):
            raise serializers.ValidationError("Ya existe una lista de precios con este nombre.")
        return nombre


class ListaPreciosFiltroSerializer(serializers.Serializer):
    """Query params del listado de listas."""

    activo = serializers.BooleanField(required=False, allow_null=True, default=None)


# --- precios de una lista -------------------------------------------------------


class PrecioDeListaSerializer(serializers.Serializer):
    """Un producto y su precio en la lista (null si no tiene: no está en la lista)."""

    producto = ProductoSerializer(source="*", read_only=True)
    precio = serializers.DecimalField(
        source="precio_en_lista",
        max_digits=12,
        decimal_places=2,
        read_only=True,
        allow_null=True,
        help_text="null si el producto no tiene precio en la lista.",
    )


class PreciosFiltroSerializer(serializers.Serializer):
    """Query params del listado de precios de una lista."""

    search = serializers.CharField(
        required=False, help_text="Busca en nombre o código del producto"
    )
    con_precio = serializers.BooleanField(
        required=False,
        allow_null=True,
        default=None,
        help_text="true: solo los que tienen precio; false: solo los que no tienen.",
    )


class PrecioField(serializers.DecimalField):
    """Precio > 0 con hasta 2 decimales. Vacío o null significa "sin precio"."""

    def __init__(self, **kwargs):
        super().__init__(
            max_digits=12,
            decimal_places=2,
            allow_null=True,
            error_messages={
                "invalid": "Ingresá un precio válido.",
                "max_digits": "El precio es demasiado grande.",
                "max_whole_digits": "El precio es demasiado grande.",
                "max_decimal_places": "El precio puede tener hasta 2 decimales.",
            },
            **kwargs,
        )

    def validate_empty_values(self, data):
        if isinstance(data, str) and not data.strip():
            return (True, None)
        return super().validate_empty_values(data)

    def to_internal_value(self, data):
        valor = super().to_internal_value(data)
        if valor <= 0:
            raise serializers.ValidationError("El precio tiene que ser mayor a 0.")
        return valor


class PrecioItemSerializer(serializers.Serializer):
    producto = serializers.IntegerField(min_value=1, help_text="Id del producto")
    precio = PrecioField(help_text='Por ejemplo "38500.00". Vacío o null quita el producto.')


class GuardarPreciosSerializer(serializers.Serializer):
    """Body de la edición de varios precios a la vez.

    Si algún ítem es inválido no se guarda ninguno, y el error dice cuál falló: trae
    `precios` con los errores por posición del ítem en el pedido (empezando en 0), solo
    de los que fallaron. Por ejemplo, si falla el tercero:
    `{"precios": {"2": {"precio": ["El precio tiene que ser mayor a 0."]}}}`.
    """

    precios = PrecioItemSerializer(many=True, allow_empty=False, max_length=1000)

    def validate_precios(self, items):
        ids = {item["producto"] for item in items}
        existentes = selectors.ids_de_productos_existentes(ids)
        errores, vistos = {}, set()
        for indice, item in enumerate(items):
            if item["producto"] not in existentes:
                errores[indice] = {"producto": ["El producto no existe."]}
            elif item["producto"] in vistos:
                errores[indice] = {"producto": ["El producto está repetido en el pedido."]}
            vistos.add(item["producto"])
        if errores:
            raise serializers.ValidationError(errores)
        return items


# --- catálogo (HU-08) -----------------------------------------------------------


class CatalogoFiltroSerializer(serializers.Serializer):
    """Query params del catálogo y de sus categorías.

    `lista` es obligatoria para ADMIN y OPERADOR. Para el CLIENTE no existe: se usa la
    de su comercio y lo que mande se ignora. Pasar `context={"elige_lista": bool}`.
    `solo_lista=True` deja solo `lista` (endpoint de categorías).
    """

    lista = serializers.PrimaryKeyRelatedField(
        queryset=ListaPrecios.objects.all(),
        help_text="Id de la lista de precios. Obligatorio para ADMIN y OPERADOR; el "
        "CLIENTE siempre ve la de su comercio.",
        error_messages={
            "required": "Elegí una lista de precios.",
            "null": "Elegí una lista de precios.",
            "does_not_exist": "La lista de precios elegida no existe.",
            "incorrect_type": "La lista de precios elegida no existe.",
        },
    )
    search = serializers.CharField(required=False, help_text="Busca en nombre o código")
    categoria = serializers.IntegerField(
        required=False, min_value=1, help_text="Id de la categoría"
    )
    con_stock = serializers.BooleanField(
        required=False, default=False, help_text="true: solo productos con stock disponible"
    )

    def __init__(self, *args, solo_lista=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.context.get("elige_lista", True):
            self.fields.pop("lista")
        if solo_lista:
            for nombre in ("search", "categoria", "con_stock"):
                self.fields.pop(nombre)


class ListaDelCatalogoSerializer(serializers.ModelSerializer):
    """Lista de precios para el selector del catálogo (ADMIN y OPERADOR)."""

    class Meta:
        model = ListaPrecios
        fields = ["id", "nombre", "activo"]
        read_only_fields = fields


class CatalogoItemSerializer(serializers.ModelSerializer):
    """Un producto del catálogo para el CLIENTE: precio de su lista y si hay stock, sin
    la cantidad."""

    categoria = CategoriaResumenSerializer(read_only=True)
    precio = serializers.DecimalField(
        source="precio_en_lista", max_digits=12, decimal_places=2, read_only=True
    )
    hay_stock = serializers.SerializerMethodField()

    class Meta:
        model = Producto
        fields = ["id", "codigo", "nombre", "presentacion", "categoria", "precio", "hay_stock"]
        read_only_fields = fields

    def get_hay_stock(self, producto) -> bool:
        return producto.stock_disponible > 0


class CatalogoItemConStockSerializer(CatalogoItemSerializer):
    """Un producto del catálogo para ADMIN y OPERADOR: además, la cantidad en stock."""

    class Meta(CatalogoItemSerializer.Meta):
        fields = [*CatalogoItemSerializer.Meta.fields, "stock_disponible"]
        read_only_fields = fields
