"""Consultas de lectura reutilizables para pedidos (filtros por rol, zona, fecha...)."""

from django.db.models import Prefetch

from .models import ItemPedido, Pedido


def pedido_con_detalle(pedido_id: int) -> Pedido:
    """Un pedido con su zona y sus ítems (con el producto) en pocas consultas."""
    return (
        Pedido.objects.select_related("zona", "cliente")
        .prefetch_related(Prefetch("items", queryset=ItemPedido.objects.select_related("producto")))
        .get(pk=pedido_id)
    )
