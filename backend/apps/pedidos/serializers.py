"""Serializers de pedidos: validan formato y tipos de la entrada y arman la salida.

Acá no van reglas de negocio.
"""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .fechas import corte_de
from .models import ItemPedido, Pedido


@extend_schema_field(OpenApiTypes.INT)
class CantidadField(serializers.Field):
    """Pasa la cantidad tal como llega: la RN-07 (entero de 1 a 999) la valida el servicio,
    así una cantidad 0, decimal o negativa responde con el código RN-07 y el ítem."""

    def to_internal_value(self, data):
        return data

    def to_representation(self, value):
        return value


class ItemEntradaSerializer(serializers.Serializer):
    producto = serializers.IntegerField(min_value=1)
    cantidad = CantidadField()


class CrearPedidoSerializer(serializers.Serializer):
    """Lo que manda el cliente para confirmar un pedido.

    Precios, subtotales y total no se leen (RN-08): si vienen en el request, se ignoran.
    `items` puede venir vacío para que la RN-07 responda con su código.
    """

    items = ItemEntradaSerializer(many=True, allow_empty=True)
    observaciones = serializers.CharField(
        max_length=500, required=False, allow_blank=True, default=""
    )


class ItemPedidoSerializer(serializers.ModelSerializer):
    producto = serializers.IntegerField(source="producto_id", read_only=True)
    codigo = serializers.CharField(source="producto.codigo", read_only=True)
    nombre = serializers.CharField(source="producto.nombre", read_only=True)
    presentacion = serializers.CharField(source="producto.presentacion", read_only=True)

    class Meta:
        model = ItemPedido
        fields = [
            "producto",
            "codigo",
            "nombre",
            "presentacion",
            "cantidad",
            "precio_unitario",
            "subtotal",
        ]
        read_only_fields = fields


class PedidoSerializer(serializers.ModelSerializer):
    """Un pedido con sus ítems y el corte de su entrega.

    `corte` es hasta cuándo se puede modificar o cancelar (RN-03), en hora de Córdoba.
    """

    corte = serializers.SerializerMethodField()
    items = ItemPedidoSerializer(many=True, read_only=True)

    class Meta:
        model = Pedido
        fields = [
            "id",
            "numero",
            "fecha_entrega",
            "corte",
            "estado",
            "total",
            "observaciones",
            "items",
        ]
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.DATETIME)
    def get_corte(self, pedido):
        return serializers.DateTimeField().to_representation(
            corte_de(pedido.fecha_entrega, pedido.zona)
        )
