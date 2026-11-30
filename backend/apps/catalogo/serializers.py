"""Serializers de catalogo: validan formato y tipos de la entrada y arman la salida.

Acá no van reglas de negocio.
"""

from rest_framework import serializers

from . import selectors
from .models import STOCK_MAXIMO, Categoria, Producto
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
