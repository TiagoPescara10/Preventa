"""Consultas de lectura reutilizables para pedidos (filtros por rol, zona, fecha...).

RN-12: toda consulta de pedidos parte de `pedidos_visibles(usuario)`, así el CLIENTE nunca
ve pedidos de otro comercio (y un pedido ajeno se responde como inexistente: 404).
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from django.db.models import (
    Count,
    DecimalField,
    Exists,
    IntegerField,
    OuterRef,
    Prefetch,
    Q,
    QuerySet,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce

from apps.clientes.models import Cliente, Zona
from apps.usuarios.models import Rol

from .fechas import hoy_en_cordoba, proximo_reparto
from .models import EstadoPedido, HistorialEstado, ItemPedido, ModificacionPedido, Pedido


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
    pedidos = _filtrar_por_entrega(
        pedidos, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta, zona_id=zona_id
    )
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


def _filtrar_por_entrega(
    pedidos: QuerySet[Pedido],
    *,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    zona_id: int | None = None,
) -> QuerySet[Pedido]:
    """Filtros de fecha de entrega (extremos incluidos) y zona, comunes al listado y al panel.

    La zona es la copiada en el pedido al confirmarlo (RN-05), no la actual del comercio.
    """
    if fecha_desde:
        pedidos = pedidos.filter(fecha_entrega__gte=fecha_desde)
    if fecha_hasta:
        pedidos = pedidos.filter(fecha_entrega__lte=fecha_hasta)
    if zona_id is not None:
        pedidos = pedidos.filter(zona_id=zona_id)
    return pedidos


# --- Panel de pedidos del día (HU-15) ----------------------------------------------------

# Los que no se preparan ni se reparten: no suman a la cantidad, al monto ni a los bultos.
ESTADOS_QUE_NO_SE_PREPARAN = (EstadoPedido.CANCELADO, EstadoPedido.NO_ENTREGADO)


@dataclass(frozen=True)
class Panel:
    fecha: date
    zona: int | None
    estado: str | None
    cantidad_pedidos: int
    monto_total: Decimal
    bultos: int
    por_estado: dict[str, int]
    clientes_sin_pedido: QuerySet[Cliente]


def fecha_del_panel(momento: datetime, zona_id: int | None = None) -> date:
    """La fecha de entrega que muestra el panel si no se elige una: el próximo reparto.

    Es el primer día desde hoy (incluido, en hora de Córdoba) en que reparte la zona elegida
    o, sin zona, alguna zona activa. Si no hay días de reparto (sin zonas, o una zona que no
    existe), hoy. Una consulta.
    """
    zonas = (
        Zona.objects.filter(pk=zona_id) if zona_id is not None else Zona.objects.filter(activo=True)
    )
    dias = {dia for dias_zona in zonas.values_list("dias_reparto", flat=True) for dia in dias_zona}
    hoy = hoy_en_cordoba(momento)
    return proximo_reparto(dias, hoy) or hoy


def panel_de_pedidos(
    *, fecha: date, zona_id: int | None = None, estado: str | None = None
) -> Panel:
    """Indicadores del panel para una fecha de entrega, calculados en la base: 2 consultas.

    - `cantidad_pedidos`, `monto_total` y `bultos` (suma de las cantidades de los ítems)
      no cuentan los CANCELADO ni los NO_ENTREGADO, y respetan el filtro de `estado`.
    - `por_estado` trae todos los estados (también los que no se preparan, con 0 si no
      hay) y no aplica el filtro de `estado`: muestra cómo se reparte la fecha y zona.
    - `clientes_sin_pedido`: ver `clientes_sin_pedido`.
    """
    pedidos = _filtrar_por_entrega(
        Pedido.objects.all(), fecha_desde=fecha, fecha_hasta=fecha, zona_id=zona_id
    )
    a_preparar = ~Q(estado__in=ESTADOS_QUE_NO_SE_PREPARAN)
    if estado:
        a_preparar &= Q(estado=estado)
    bultos_del_pedido = (
        ItemPedido.objects.filter(pedido=OuterRef("pk"))
        .values("pedido")
        .annotate(bultos=Sum("cantidad"))
        .values("bultos")
    )
    datos = pedidos.annotate(
        bultos_del_pedido=Subquery(bultos_del_pedido, output_field=IntegerField())
    ).aggregate(
        cantidad_pedidos=Count("pk", filter=a_preparar),
        monto_total=Coalesce(
            Sum("total", filter=a_preparar),
            Value(Decimal("0.00")),
            output_field=DecimalField(max_digits=14, decimal_places=2),
        ),
        bultos=Coalesce(Sum("bultos_del_pedido", filter=a_preparar), 0),
        **{f"estado_{valor}": Count("pk", filter=Q(estado=valor)) for valor in EstadoPedido.values},
    )
    return Panel(
        fecha=fecha,
        zona=zona_id,
        estado=estado or None,
        cantidad_pedidos=datos["cantidad_pedidos"],
        monto_total=datos["monto_total"],
        bultos=datos["bultos"],
        por_estado={valor: datos[f"estado_{valor}"] for valor in EstadoPedido.values},
        clientes_sin_pedido=clientes_sin_pedido(fecha, zona_id=zona_id),
    )


def clientes_sin_pedido(fecha: date, *, zona_id: int | None = None) -> QuerySet[Cliente]:
    """Comercios activos que todavía no pidieron para `fecha`, para llamarlos.

    Solo los de zonas que reparten ese día de la semana: los demás no pueden tener pedido
    para esa fecha. Un pedido CANCELADO no cuenta como pedido (RN-04: pueden hacer otro);
    uno NO_ENTREGADO sí, porque el comercio pidió. Ordenados por nombre de fantasía, con la
    zona en la misma consulta.
    """
    pidio = Pedido.objects.filter(cliente=OuterRef("pk"), fecha_entrega=fecha).exclude(
        estado=EstadoPedido.CANCELADO
    )
    clientes = (
        Cliente.objects.filter(activo=True, zona__dias_reparto__contains=[fecha.weekday()])
        .exclude(Exists(pidio))
        .select_related("zona")
        .order_by("nombre_fantasia", "id")
    )
    if zona_id is not None:
        clientes = clientes.filter(zona_id=zona_id)
    return clientes
