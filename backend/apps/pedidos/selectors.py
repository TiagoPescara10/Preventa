"""Consultas de lectura reutilizables para pedidos (filtros por rol, zona, fecha...).

RN-12: toda consulta de pedidos parte de `pedidos_visibles(usuario)`, así el CLIENTE nunca
ve pedidos de otro comercio (y un pedido ajeno se responde como inexistente: 404).
"""

from datetime import date

from django.db.models import Count, Prefetch, Q, QuerySet

from apps.usuarios.models import Rol

from .models import HistorialEstado, ItemPedido, ModificacionPedido, Pedido


def pedidos_visibles(usuario) -> QuerySet[Pedido]:
    """RN-12: el CLIENTE ve solo los pedidos de su comercio; ADMIN y OPERADOR, todos."""
    pedidos = Pedido.objects.all()
    if usuario.rol == Rol.CLIENTE:
        pedidos = pedidos.filter(cliente_id=usuario.cliente_id)
    return pedidos


def listar_pedidos(
    usuario,
    *,
    estado: str | None = None,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    zona_id: int | None = None,
    cliente_id: int | None = None,
    busqueda: str | None = None,
) -> QuerySet[Pedido]:
    """Pedidos visibles para `usuario`, del más nuevo (el último confirmado) al más viejo.

    Cada pedido trae el comercio y `cantidad_items`, en una sola consulta (sin N+1).
    Las fechas filtran la fecha de entrega e incluyen los extremos. `busqueda` busca en
    el número, el nombre de fantasía y la razón social, sin distinguir mayúsculas.
    """
    pedidos = (
        pedidos_visibles(usuario)
        .select_related("cliente")
        .annotate(cantidad_items=Count("items"))
        .order_by("-creado_en", "-id")
    )
    if estado:
        pedidos = pedidos.filter(estado=estado)
    if fecha_desde:
        pedidos = pedidos.filter(fecha_entrega__gte=fecha_desde)
    if fecha_hasta:
        pedidos = pedidos.filter(fecha_entrega__lte=fecha_hasta)
    if zona_id is not None:
        pedidos = pedidos.filter(zona_id=zona_id)
    if cliente_id is not None:
        pedidos = pedidos.filter(cliente_id=cliente_id)
    if busqueda := (busqueda or "").strip():
        pedidos = pedidos.filter(
            Q(numero__icontains=busqueda)
            | Q(cliente__nombre_fantasia__icontains=busqueda)
            | Q(cliente__razon_social__icontains=busqueda)
        )
    return pedidos


def pedidos_con_detalle(usuario) -> QuerySet[Pedido]:
    """Pedidos visibles para `usuario` con todo lo del detalle en 4 consultas fijas.

    Cliente y zona van en la consulta del pedido; los ítems (con su producto), el
    historial y las modificaciones (con su usuario) en una consulta cada uno.
    """
    return (
        pedidos_visibles(usuario)
        .select_related("cliente", "zona")
        .prefetch_related(
            Prefetch("items", queryset=ItemPedido.objects.select_related("producto")),
            Prefetch(
                "historial",
                queryset=HistorialEstado.objects.select_related("usuario").order_by("fecha", "id"),
            ),
            Prefetch(
                "modificaciones",
                queryset=ModificacionPedido.objects.select_related("usuario").order_by(
                    "fecha", "id"
                ),
            ),
        )
    )
