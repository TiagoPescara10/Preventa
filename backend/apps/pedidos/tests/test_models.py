"""Modelos de pedidos y restricciones de la base de datos.

Las filas se crean con .create() (sin full_clean), así que lo que se rechaza acá lo
rechaza la base misma: es el respaldo de las reglas que aplica services.py.
"""

from datetime import date
from decimal import Decimal

import pytest
from django.db import IntegrityError, connection, transaction
from django.db.models import ProtectedError

from apps.catalogo.tests.factories import ProductoFactory
from apps.clientes.tests.factories import ClienteFactory
from apps.pedidos.models import (
    TRANSICIONES,
    ContadorPedidos,
    EstadoPedido,
    HistorialEstado,
    ItemPedido,
    Pedido,
)

from .factories import HistorialEstadoFactory, ItemPedidoFactory, PedidoFactory

pytestmark = pytest.mark.django_db

MARTES = date(2026, 12, 8)
VIERNES = date(2026, 12, 11)


def rechaza(restriccion: str):
    """La base rechaza la operación y el error nombra la restricción esperada."""
    return pytest.raises(IntegrityError, match=restriccion)


# --- Pedido ---------------------------------------------------------------------------


def test_un_pedido_nace_confirmado_y_con_total_cero():
    pedido = PedidoFactory()

    assert pedido.estado == EstadoPedido.CONFIRMADO
    assert pedido.total == Decimal("0.00")
    assert str(pedido) == f"{pedido.numero} · {pedido.cliente.nombre_fantasia}"


def test_rn14_la_base_rechaza_numeros_repetidos():
    PedidoFactory(numero="A-1001")

    with pytest.raises(IntegrityError, match="numero"), transaction.atomic():
        PedidoFactory(numero="A-1001")


@pytest.mark.parametrize("numero", ["1001", "a-1001", "A1001", "A-", "A-10x1", ""])
def test_la_base_rechaza_numeros_sin_el_formato_a_1001(numero):
    with rechaza("pedido_numero_con_prefijo"), transaction.atomic():
        PedidoFactory(numero=numero)


def test_la_base_rechaza_un_estado_que_no_existe():
    with rechaza("pedido_estado_valido"), transaction.atomic():
        PedidoFactory(estado="PERDIDO")


def test_la_base_rechaza_un_total_negativo():
    with rechaza("pedido_total_no_negativo"), transaction.atomic():
        PedidoFactory(total=Decimal("-0.01"))


def test_rn04_la_base_rechaza_dos_pedidos_activos_del_mismo_cliente_y_fecha():
    cliente = ClienteFactory()
    PedidoFactory(cliente=cliente, fecha_entrega=MARTES)

    with rechaza("pedido_uno_activo_por_cliente_y_fecha"), transaction.atomic():
        PedidoFactory(cliente=cliente, fecha_entrega=MARTES, estado=EstadoPedido.EN_PREPARACION)


def test_rn04_un_pedido_cancelado_no_ocupa_la_fecha():
    cliente = ClienteFactory()
    PedidoFactory(cliente=cliente, fecha_entrega=MARTES, estado=EstadoPedido.CANCELADO)
    PedidoFactory(cliente=cliente, fecha_entrega=MARTES, estado=EstadoPedido.CANCELADO)

    PedidoFactory(cliente=cliente, fecha_entrega=MARTES)

    assert Pedido.objects.filter(cliente=cliente, fecha_entrega=MARTES).count() == 3


def test_rn04_la_base_no_deja_reactivar_un_cancelado_si_la_fecha_ya_esta_ocupada():
    cliente = ClienteFactory()
    cancelado = PedidoFactory(cliente=cliente, fecha_entrega=MARTES, estado=EstadoPedido.CANCELADO)
    PedidoFactory(cliente=cliente, fecha_entrega=MARTES)

    cancelado.estado = EstadoPedido.CONFIRMADO
    with rechaza("pedido_uno_activo_por_cliente_y_fecha"), transaction.atomic():
        cancelado.save()


def test_rn04_se_permiten_otra_fecha_u_otro_cliente():
    cliente = ClienteFactory()
    PedidoFactory(cliente=cliente, fecha_entrega=MARTES)

    PedidoFactory(cliente=cliente, fecha_entrega=VIERNES)
    PedidoFactory(fecha_entrega=MARTES)

    assert Pedido.objects.count() == 3


def test_rn09_no_se_puede_borrar_un_cliente_con_pedidos():
    pedido = PedidoFactory()

    with pytest.raises(ProtectedError):
        pedido.cliente.delete()


def test_rn09_no_se_puede_borrar_la_zona_ni_el_usuario_de_un_pedido():
    pedido = PedidoFactory()
    # La zona del pedido es otra que la del cliente: así la protege el pedido y no el cliente.
    otra_zona = ClienteFactory().zona
    Pedido.objects.filter(pk=pedido.pk).update(zona=otra_zona)
    otra_zona.clientes.all().delete()

    with pytest.raises(ProtectedError):
        otra_zona.delete()
    with pytest.raises(ProtectedError):
        pedido.creado_por.delete()


def test_existen_los_indices_de_la_especificacion():
    with connection.cursor() as cursor:
        restricciones = connection.introspection.get_constraints(cursor, Pedido._meta.db_table)
    indices = [r["columns"] for r in restricciones.values() if r["index"]]

    assert ["fecha_entrega", "estado"] in indices
    assert ["cliente_id"] in indices


# --- ItemPedido -----------------------------------------------------------------------


def test_un_item_valido_se_guarda():
    item = ItemPedidoFactory(cantidad=3, precio_unitario=Decimal("38500.00"))

    assert item.subtotal == Decimal("115500.00")
    assert str(item) == f"3 × {item.producto}"


@pytest.mark.parametrize("cantidad", [1, 999])
def test_rn07_la_base_acepta_cantidades_en_los_bordes(cantidad):
    item = ItemPedidoFactory(cantidad=cantidad)

    assert item.cantidad == cantidad


@pytest.mark.parametrize("cantidad", [0, 1000])
def test_rn07_la_base_rechaza_cantidades_fuera_de_1_a_999(cantidad):
    with rechaza("item_cantidad_entre_1_y_999"), transaction.atomic():
        ItemPedidoFactory(cantidad=cantidad)


def test_rn07_la_base_rechaza_cantidades_negativas():
    with pytest.raises(IntegrityError), transaction.atomic():
        ItemPedidoFactory(cantidad=-1)


def test_rn07_la_base_rechaza_el_mismo_producto_dos_veces_en_un_pedido():
    pedido = PedidoFactory()
    producto = ProductoFactory()
    ItemPedidoFactory(pedido=pedido, producto=producto)

    with rechaza("item_producto_unico_por_pedido"), transaction.atomic():
        ItemPedidoFactory(pedido=pedido, producto=producto)


def test_rn07_el_mismo_producto_puede_estar_en_pedidos_distintos():
    producto = ProductoFactory()
    ItemPedidoFactory(producto=producto)
    ItemPedidoFactory(producto=producto)

    assert ItemPedido.objects.filter(producto=producto).count() == 2


@pytest.mark.parametrize("precio", [Decimal("0.00"), Decimal("-1.00")])
def test_rn05_la_base_rechaza_un_precio_unitario_que_no_es_mayor_a_cero(precio):
    with rechaza("item_precio_unitario_mayor_a_cero"), transaction.atomic():
        ItemPedidoFactory(precio_unitario=precio, subtotal=Decimal("0.00"))


def test_rn08_la_base_rechaza_un_subtotal_que_no_es_cantidad_por_precio():
    with rechaza("item_subtotal_igual_cantidad_por_precio"), transaction.atomic():
        ItemPedidoFactory(cantidad=2, precio_unitario=Decimal("38500.00"), subtotal=Decimal("1.00"))


def test_rn09_no_se_puede_borrar_un_producto_que_esta_en_un_pedido():
    item = ItemPedidoFactory()

    with pytest.raises(ProtectedError):
        item.producto.delete()


# --- HistorialEstado ------------------------------------------------------------------


def test_el_alta_queda_en_el_historial_sin_estado_anterior():
    alta = HistorialEstadoFactory()

    assert alta.estado_anterior is None
    assert alta.motivo == ""
    assert str(alta) == f"{alta.pedido.numero}: alta → CONFIRMADO"


@pytest.mark.parametrize(
    ("anterior", "nuevo"),
    [(anterior, nuevo) for anterior, siguientes in TRANSICIONES.items() for nuevo in siguientes],
)
def test_rn10_la_base_acepta_cada_transicion_del_diagrama(anterior, nuevo):
    cambio = HistorialEstadoFactory(estado_anterior=anterior, estado_nuevo=nuevo)

    assert HistorialEstado.objects.filter(pk=cambio.pk).exists()


def test_rn10_el_diagrama_tiene_seis_transiciones():
    assert sum(len(siguientes) for siguientes in TRANSICIONES.values()) == 6


@pytest.mark.parametrize(
    ("anterior", "nuevo"),
    [
        (EstadoPedido.ENTREGADO, EstadoPedido.CONFIRMADO),
        (EstadoPedido.CONFIRMADO, EstadoPedido.DESPACHADO),
        (EstadoPedido.DESPACHADO, EstadoPedido.CANCELADO),
        (EstadoPedido.CANCELADO, EstadoPedido.CONFIRMADO),
        (EstadoPedido.CONFIRMADO, EstadoPedido.CONFIRMADO),
        (None, EstadoPedido.EN_PREPARACION),
        ("CONFIRMADO", "PERDIDO"),
        ("PERDIDO", "CONFIRMADO"),
    ],
)
def test_rn10_la_base_rechaza_transiciones_fuera_del_diagrama(anterior, nuevo):
    with rechaza("historial_transicion_permitida"), transaction.atomic():
        HistorialEstadoFactory(estado_anterior=anterior, estado_nuevo=nuevo)


def test_el_historial_se_ordena_por_fecha():
    pedido = PedidoFactory()
    alta = HistorialEstadoFactory(pedido=pedido)
    preparacion = HistorialEstadoFactory(
        pedido=pedido,
        estado_anterior=EstadoPedido.CONFIRMADO,
        estado_nuevo=EstadoPedido.EN_PREPARACION,
    )

    assert list(pedido.historial.all()) == [alta, preparacion]


def test_rn09_no_se_puede_borrar_un_usuario_que_cambio_un_estado():
    cambio = HistorialEstadoFactory()
    # El usuario del cambio es otro que el que creó el pedido.
    otro = PedidoFactory().creado_por
    HistorialEstado.objects.filter(pk=cambio.pk).update(usuario=otro)
    Pedido.objects.filter(creado_por=otro).delete()

    with pytest.raises(ProtectedError):
        otro.delete()


# --- ContadorPedidos ------------------------------------------------------------------


def test_la_migracion_deja_el_contador_listo_para_el_a_1001():
    contador = ContadorPedidos.objects.get(prefijo="A")

    assert contador.ultimo == 1000
    assert str(contador) == "A: 1000"


def test_la_base_rechaza_dos_contadores_con_el_mismo_prefijo():
    with pytest.raises(IntegrityError, match="prefijo"), transaction.atomic():
        ContadorPedidos.objects.create(prefijo="A", ultimo=5)


def test_la_base_rechaza_un_prefijo_que_no_es_de_mayusculas():
    with rechaza("contador_prefijo_en_mayusculas"), transaction.atomic():
        ContadorPedidos.objects.create(prefijo="b-", ultimo=0)
