"""Tests de modificar y cancelar pedidos (HU-12 y HU-14): RN-03, RN-11 y lo que se reaplica
de crear_pedido (RN-01, RN-05, RN-06, RN-07, RN-08, RN-09).

Escenario de test_crear_pedido.py: Zona Norte (martes y viernes, corte 18:00, mínimo
$150.000), yerba a $38.500 (50 bultos) y aceite a $20.000 (5 bultos). El pedido base se
confirma el lunes 7/12 a las 10:00 con 4 yerbas y 2 aceites ($194.000): sale el martes
8/12, su corte es el lunes 7/12 a las 18:00 y deja 46 yerbas y 3 aceites.
"""

import re
import threading
from contextlib import suppress
from decimal import Decimal

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalogo.models import Precio, Producto
from apps.catalogo.tests.factories import PrecioFactory, ProductoFactory
from apps.clientes.models import Cliente
from apps.clientes.tests.factories import ZonaFactory
from apps.pedidos import services
from apps.pedidos.models import (
    EstadoPedido,
    HistorialEstado,
    ItemPedido,
    ModificacionPedido,
    Pedido,
)
from apps.pedidos.serializers import PedidoSerializer
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory
from core.exceptions import ReglaDeNegocioError

from .test_crear_pedido import LUNES_10, MARTES, armar_escenario, cba, crear, falla, item

ANTES_DEL_CORTE = cba(7, 17, 59)
EN_EL_CORTE = cba(7, 18, 0)  # el minuto exacto: ya no llega (RN-02 y RN-03)
DESPUES_DEL_CORTE = cba(7, 18, 1)
ROLES = [Rol.CLIENTE, Rol.OPERADOR, Rol.ADMIN]


def preparar():
    e = armar_escenario()
    e.operador = UsuarioFactory(rol=Rol.OPERADOR, nombre="Marta Operadora")
    e.admin = UsuarioFactory(rol=Rol.ADMIN, nombre="Raúl Admin")
    e.pedido = crear(e, [item(e.yerba, 4), item(e.aceite, 2)])
    return e


@pytest.fixture
def e(db):
    return preparar()


def usuario(e, rol):
    return {Rol.CLIENTE: e.usuario, Rol.OPERADOR: e.operador, Rol.ADMIN: e.admin}[rol]


def modificar(e, items, *, por=None, momento=LUNES_10):
    return services.modificar_pedido(e.pedido, items, por or e.usuario, momento)


def cancelar(e, *, por=None, momento=LUNES_10, motivo=None):
    return services.cancelar_pedido(e.pedido, por or e.usuario, momento, motivo=motivo)


def poner_estado(e, estado):
    Pedido.objects.filter(pk=e.pedido.pk).update(estado=estado)
    e.pedido.refresh_from_db()


def stock(e):
    e.yerba.refresh_from_db()
    e.aceite.refresh_from_db()
    return e.yerba.stock_disponible, e.aceite.stock_disponible


def renglones(e):
    return [
        (i.producto_id, i.cantidad, i.precio_unitario, i.subtotal)
        for i in ItemPedido.objects.filter(pedido=e.pedido).order_by("producto_id")
    ]


def sin_cambios(e, renglones_antes, total_antes=Decimal("194000.00"), stock_antes=(46, 3)):
    """Nada cambió: ítems, total, estado, stock, historial y modificaciones."""
    e.pedido.refresh_from_db()
    assert renglones(e) == renglones_antes
    assert e.pedido.total == total_antes
    assert stock(e) == stock_antes
    assert not ModificacionPedido.objects.exists()


# --- modificar: camino feliz -------------------------------------------------------------


@pytest.mark.parametrize("rol", ROLES)
def test_rn03_modificar_antes_del_corte_funciona_para_los_tres_roles(e, rol):
    modificar(e, [item(e.yerba, 5)], por=usuario(e, rol), momento=ANTES_DEL_CORTE)

    e.pedido.refresh_from_db()
    assert renglones(e) == [(e.yerba.pk, 5, Decimal("38500.00"), Decimal("192500.00"))]
    assert e.pedido.total == Decimal("192500.00")
    assert stock(e) == (45, 5)
    modificacion = ModificacionPedido.objects.get()
    assert modificacion.usuario == usuario(e, rol)
    assert modificacion.fecha == ANTES_DEL_CORTE
    assert (modificacion.total_anterior, modificacion.total_nuevo) == (
        Decimal("194000.00"),
        Decimal("192500.00"),
    )
    assert modificacion.cambios == [
        {"producto": e.yerba.pk, "nombre": "Yerba Playadito 1 kg", "antes": 4, "despues": 5},
        {"producto": e.aceite.pk, "nombre": "Aceite Cocinero 1,5 L", "antes": 2, "despues": 0},
    ]


def test_modificar_no_cambia_numero_fecha_estado_ni_historial(e):
    modificar(e, [item(e.yerba, 5)])

    e.pedido.refresh_from_db()
    assert (e.pedido.numero, e.pedido.fecha_entrega, e.pedido.estado) == (
        "A-1001",
        MARTES,
        EstadoPedido.CONFIRMADO,
    )
    assert HistorialEstado.objects.filter(pedido=e.pedido).count() == 1  # solo el alta


def test_modificar_agrega_un_producto_nuevo(e):
    fideos = ProductoFactory(nombre="Fideos Lucchetti", stock_disponible=10)
    PrecioFactory(lista=e.lista, producto=fideos, precio=Decimal("9000.00"))

    modificar(e, [item(e.yerba, 4), item(e.aceite, 2), item(fideos, 3)])

    fideos.refresh_from_db()
    assert fideos.stock_disponible == 7
    e.pedido.refresh_from_db()
    assert e.pedido.total == Decimal("221000.00")
    assert ModificacionPedido.objects.get().cambios == [
        {"producto": fideos.pk, "nombre": "Fideos Lucchetti", "antes": 0, "despues": 3}
    ]


def test_modificar_sin_cambios_no_guarda_nada(e):
    antes = renglones(e)

    resultado = modificar(e, [item(e.aceite, 2), item(e.yerba, 4)])  # otro orden, igual

    assert resultado.pk == e.pedido.pk
    sin_cambios(e, antes)


def test_dos_modificaciones_quedan_registradas_en_orden(e):
    modificar(e, [item(e.yerba, 5)], momento=cba(7, 11))
    modificar(e, [item(e.yerba, 6)], por=e.operador, momento=cba(7, 12))

    filas = list(ModificacionPedido.objects.order_by("fecha"))
    assert [(f.usuario, f.total_nuevo) for f in filas] == [
        (e.usuario, Decimal("192500.00")),
        (e.operador, Decimal("231000.00")),
    ]


# --- RN-03: estado y corte ---------------------------------------------------------------


@pytest.mark.parametrize(
    "momento", [EN_EL_CORTE, DESPUES_DEL_CORTE], ids=["en-el-corte", "despues"]
)
@pytest.mark.parametrize("rol", ROLES)
def test_rn03_despues_del_corte_nadie_modifica(e, rol, momento):
    antes = renglones(e)

    with falla("RN-03", 409) as error:
        modificar(e, [item(e.yerba, 5)], por=usuario(e, rol), momento=momento)

    assert error.value.detalle == (
        "Ya pasó el corte del pedido A-1001 (lunes 7/12 a las 18:00): ya no se puede modificar."
    )
    sin_cambios(e, antes)


@pytest.mark.parametrize(
    "estado",
    [s for s in EstadoPedido if s != EstadoPedido.CONFIRMADO],
)
def test_rn03_solo_se_modifica_un_pedido_confirmado_aunque_falte_para_el_corte(e, estado):
    poner_estado(e, estado)
    antes = renglones(e)

    with falla("RN-03", 409, contiene="solo se puede modificar mientras está «Confirmado»"):
        modificar(e, [item(e.yerba, 5)], por=e.admin)

    sin_cambios(e, antes)


def test_rn03_en_preparacion_no_se_modifica_aunque_falte_para_el_corte(e):
    poner_estado(e, EstadoPedido.EN_PREPARACION)

    with falla("RN-03", 409) as error:
        modificar(e, [item(e.yerba, 5)], por=e.operador)

    assert error.value.detalle == (
        "El pedido A-1001 está «En preparación»: solo se puede modificar mientras está "
        "«Confirmado»."
    )


def test_rn03_un_cliente_no_modifica_un_pedido_ajeno(e):
    otro = UsuarioFactory(rol=Rol.CLIENTE)

    with falla("RN-03", 403):
        modificar(e, [item(e.yerba, 5)], por=otro)


def test_rn03_el_corte_es_el_de_la_zona_copiada_en_el_pedido(e):
    # El cliente se pasa a una zona con corte a las 9: el pedido sigue con el de las 18.
    Cliente.objects.filter(pk=e.cliente.pk).update(zona=ZonaFactory(hora_corte=cba(7, 9).time()))

    modificar(e, [item(e.yerba, 5)], momento=cba(7, 17))

    assert ModificacionPedido.objects.exists()


# --- RN-05: precios ----------------------------------------------------------------------


def test_rn05_los_items_sin_cambios_conservan_su_precio_y_los_cambiados_toman_el_vigente(e):
    Precio.objects.filter(producto=e.yerba).update(precio=Decimal("41000.00"))
    Precio.objects.filter(producto=e.aceite).update(precio=Decimal("21000.00"))

    modificar(e, [item(e.yerba, 4), item(e.aceite, 3)])

    assert renglones(e) == [
        (e.yerba.pk, 4, Decimal("38500.00"), Decimal("154000.00")),
        (e.aceite.pk, 3, Decimal("21000.00"), Decimal("63000.00")),
    ]
    e.pedido.refresh_from_db()
    assert e.pedido.total == Decimal("217000.00")


def test_rn05_bajar_la_cantidad_tambien_toma_el_precio_vigente(e):
    Precio.objects.filter(producto=e.yerba).update(precio=Decimal("41000.00"))

    modificar(e, [item(e.yerba, 5), item(e.aceite, 2)])

    assert renglones(e)[0] == (e.yerba.pk, 5, Decimal("41000.00"), Decimal("205000.00"))


def test_rn05_un_producto_nuevo_sin_precio_en_la_lista_devuelve_400(e):
    sin_precio = ProductoFactory(nombre="Café La Virginia")
    antes = renglones(e)

    with falla("RN-05", item=sin_precio.pk):
        modificar(e, [item(e.yerba, 4), item(sin_precio, 1)])

    sin_cambios(e, antes)


def test_rn05_un_item_sin_cambios_queda_aunque_ya_no_tenga_precio(e):
    Precio.objects.filter(producto=e.aceite).delete()

    modificar(e, [item(e.yerba, 5), item(e.aceite, 2)])

    assert renglones(e)[1] == (e.aceite.pk, 2, Decimal("20000.00"), Decimal("40000.00"))


def test_rn05_cambiar_la_cantidad_de_un_item_que_ya_no_tiene_precio_devuelve_400(e):
    Precio.objects.filter(producto=e.aceite).delete()

    with falla("RN-05", item=e.aceite.pk):
        modificar(e, [item(e.yerba, 4), item(e.aceite, 1)])


# --- RN-09: baja lógica ------------------------------------------------------------------


def test_rn09_un_item_sin_cambios_queda_aunque_el_producto_se_haya_desactivado(e):
    Producto.objects.filter(pk=e.aceite.pk).update(activo=False)

    modificar(e, [item(e.yerba, 5), item(e.aceite, 2)])

    assert [r[0] for r in renglones(e)] == [e.yerba.pk, e.aceite.pk]


def test_rn09_cambiar_la_cantidad_de_un_producto_inactivo_devuelve_400(e):
    Producto.objects.filter(pk=e.aceite.pk).update(activo=False)

    with falla("RN-09", item=e.aceite.pk, contiene="ya no está disponible"):
        modificar(e, [item(e.yerba, 4), item(e.aceite, 1)])


def test_rn09_agregar_un_producto_inactivo_devuelve_400(e):
    inactivo = ProductoFactory(activo=False)
    PrecioFactory(lista=e.lista, producto=inactivo)

    with falla("RN-09", item=inactivo.pk):
        modificar(e, [item(e.yerba, 4), item(inactivo, 1)])


def test_rn09_agregar_un_producto_inexistente_devuelve_400(e):
    with falla("RN-09", item=999999):
        modificar(e, [item(e.yerba, 4), {"producto": 999999, "cantidad": 1}])


def test_rn09_un_comercio_inactivo_no_puede_modificar(e):
    Cliente.objects.filter(pk=e.cliente.pk).update(activo=False)
    antes = renglones(e)

    with falla("RN-09", 403):
        modificar(e, [item(e.yerba, 5)], por=e.operador)

    sin_cambios(e, antes)


# --- RN-07: cantidades e ítems -----------------------------------------------------------


@pytest.mark.parametrize(
    ("items_nuevos", "contiene"),
    [
        pytest.param("vacio", "al menos un producto", id="vacio"),
        pytest.param("repetido", "repetido", id="repetido"),
        pytest.param("cero", "número entero de 1 a 999", id="cero"),
        pytest.param("mil", "número entero de 1 a 999", id="mil"),
        pytest.param("true", "número entero de 1 a 999", id="true-igual-a-la-cantidad"),
    ],
)
def test_rn07_items_invalidos_devuelven_400_sin_cambiar_nada(e, items_nuevos, contiene):
    casos = {
        "vacio": [],
        "repetido": [item(e.yerba, 4), item(e.yerba, 2)],
        "cero": [item(e.yerba, 0)],
        "mil": [item(e.yerba, 1000)],
        # El pedido tiene 2 aceites: True == 1 en Python, pero no es una cantidad. Se usa
        # un pedido con 1 aceite para que "sin cambios" no lo deje pasar.
        "true": [item(e.yerba, 4), item(e.aceite, True)],
    }
    if items_nuevos == "true":
        modificar(e, [item(e.yerba, 4), item(e.aceite, 1)])
        ModificacionPedido.objects.all().delete()
    antes, total_antes, stock_antes = renglones(e), Pedido.objects.get().total, stock(e)

    with pytest.raises(ReglaDeNegocioError) as error:
        modificar(e, casos[items_nuevos])

    assert (error.value.codigo, error.value.status_code) == ("RN-07", 400)
    assert contiene in error.value.detalle
    sin_cambios(e, antes, total_antes, stock_antes)


# --- RN-06: stock de la diferencia ------------------------------------------------------


def test_rn06_subir_la_cantidad_descuenta_solo_la_diferencia(e):
    modificar(e, [item(e.yerba, 7), item(e.aceite, 2)])

    assert stock(e) == (43, 3)


def test_rn06_bajar_la_cantidad_devuelve_la_diferencia(e):
    modificar(e, [item(e.yerba, 4), item(e.aceite, 1)])

    assert stock(e) == (46, 4)


def test_rn06_se_puede_llegar_al_stock_mas_lo_ya_reservado(e):
    # Quedan 3 aceites y el pedido tiene 2: puede llegar a 5.
    modificar(e, [item(e.yerba, 4), item(e.aceite, 5)])

    assert stock(e) == (46, 0)


def test_rn06_pasarse_informa_el_maximo_contando_lo_ya_reservado(e):
    antes = renglones(e)

    with falla("RN-06", item=e.aceite.pk) as error:
        modificar(e, [item(e.yerba, 4), item(e.aceite, 6)])

    assert error.value.detalle == "Solo podés pedir hasta 5 bultos de Aceite Cocinero 1,5 L."
    sin_cambios(e, antes)


def test_rn06_sin_stock_no_impide_dejar_lo_que_ya_estaba_reservado(e):
    Producto.objects.filter(pk=e.aceite.pk).update(stock_disponible=0)

    modificar(e, [item(e.yerba, 5), item(e.aceite, 2)])

    assert stock(e) == (45, 0)


def test_rn06_un_producto_nuevo_sin_stock_devuelve_400(e):
    agotado = ProductoFactory(nombre="Azúcar Ledesma", stock_disponible=0)
    PrecioFactory(lista=e.lista, producto=agotado)

    with falla("RN-06", item=agotado.pk) as error:
        modificar(e, [item(e.yerba, 4), item(agotado, 1)])

    assert error.value.detalle == "Azúcar Ledesma se quedó sin stock: sacalo del pedido."


def test_rn06_bloquea_los_productos_viejos_y_nuevos_en_orden_de_id(e):
    fideos = ProductoFactory(stock_disponible=10)
    PrecioFactory(lista=e.lista, producto=fideos)

    with CaptureQueriesContext(connection) as consultas:
        modificar(e, [item(fideos, 4), item(e.yerba, 4)])  # saca el aceite

    (bloqueo,) = [
        q["sql"]
        for q in consultas.captured_queries
        if "FOR UPDATE" in q["sql"] and 'FROM "catalogo_producto"' in q["sql"]
    ]
    ids = {int(i) for i in re.search(r"IN \(([^)]*)\)", bloqueo).group(1).split(", ")}
    assert ids == {e.yerba.pk, e.aceite.pk, fideos.pk}
    assert 'ORDER BY "catalogo_producto"."id" ASC' in bloqueo


# --- RN-08 y RN-01: total y mínimo -------------------------------------------------------


def test_rn08_el_total_se_recalcula_ignorando_precios_enviados(e):
    modificar(e, [item(e.yerba, 5, precio_unitario="1.00", subtotal="1.00"), item(e.aceite, 2)])

    e.pedido.refresh_from_db()
    assert e.pedido.total == Decimal("232500.00")


def test_rn01_modificar_bajando_del_minimo_se_rechaza(e):
    antes = renglones(e)

    with falla("RN-01", contiene="Faltan") as error:
        modificar(e, [item(e.yerba, 3), item(e.aceite, 1)])  # $135.500

    assert error.value.detalle.startswith("El pedido mínimo de Zona Norte es")
    sin_cambios(e, antes)


def test_rn01_quedar_justo_en_el_minimo_se_acepta(e):
    e.zona.monto_minimo = Decimal("192500.00")
    e.zona.save()

    modificar(e, [item(e.yerba, 5)])

    e.pedido.refresh_from_db()
    assert e.pedido.total == Decimal("192500.00")


def test_rn01_usa_el_minimo_de_la_zona_copiada_en_el_pedido(e):
    # El cliente se pasa a una zona de mínimo más alto: el pedido sigue en Zona Norte.
    Cliente.objects.filter(pk=e.cliente.pk).update(
        zona=ZonaFactory(monto_minimo=Decimal("999999.00"))
    )

    modificar(e, [item(e.yerba, 5)])

    assert ModificacionPedido.objects.exists()


def test_orden_rn06_antes_que_rn01(e):
    # Se pasa del stock y además baja del mínimo: informa primero el stock (como al crear).
    with falla("RN-06", item=e.aceite.pk):
        modificar(e, [item(e.aceite, 6)])


# --- atomicidad -------------------------------------------------------------------------


def test_si_falla_al_registrar_la_modificacion_no_queda_nada(e, monkeypatch):
    antes = renglones(e)

    def romper(**kwargs):
        raise RuntimeError("falla simulada")

    monkeypatch.setattr(ModificacionPedido.objects, "create", romper)

    with pytest.raises(RuntimeError):
        modificar(e, [item(e.yerba, 6), item(e.aceite, 1)])

    sin_cambios(e, antes)


def test_si_falla_al_registrar_la_cancelacion_no_se_devuelve_el_stock(e, monkeypatch):
    def romper(objs, *args, **kwargs):
        raise RuntimeError("falla simulada")

    monkeypatch.setattr(HistorialEstado.objects, "bulk_create", romper)

    with pytest.raises(RuntimeError):
        cancelar(e)

    e.pedido.refresh_from_db()
    assert e.pedido.estado == EstadoPedido.CONFIRMADO
    assert stock(e) == (46, 3)


# --- cancelar: RN-03 antes del corte -----------------------------------------------------


@pytest.mark.parametrize("rol", ROLES)
def test_rn03_cancelar_antes_del_corte_sin_motivo_para_los_tres_roles(e, rol):
    cancelar(e, por=usuario(e, rol), momento=ANTES_DEL_CORTE)

    e.pedido.refresh_from_db()
    assert e.pedido.estado == EstadoPedido.CANCELADO
    assert stock(e) == (50, 5)
    cambio = HistorialEstado.objects.filter(pedido=e.pedido).latest("id")
    assert (cambio.estado_anterior, cambio.estado_nuevo) == ("CONFIRMADO", "CANCELADO")
    assert (cambio.usuario, cambio.fecha, cambio.motivo) == (
        usuario(e, rol),
        ANTES_DEL_CORTE,
        "",
    )


def test_rn03_el_motivo_opcional_queda_en_el_historial(e):
    cancelar(e, motivo="  Me equivoqué de fecha  ")

    assert HistorialEstado.objects.latest("id").motivo == "Me equivoqué de fecha"


def test_rn03_un_cliente_no_cancela_un_pedido_ajeno(e):
    with falla("RN-03", 403):
        cancelar(e, por=UsuarioFactory(rol=Rol.CLIENTE))


def test_cancelar_un_pedido_modificado_devuelve_las_cantidades_nuevas(e):
    modificar(e, [item(e.yerba, 10)])

    cancelar(e)

    assert stock(e) == (50, 5)


# --- cancelar: RN-11 después del corte o en preparación -------------------------------


@pytest.mark.parametrize(
    "momento", [EN_EL_CORTE, DESPUES_DEL_CORTE], ids=["en-el-corte", "despues"]
)
def test_rn11_despues_del_corte_el_admin_cancela_con_motivo(e, momento):
    cancelar(e, por=e.admin, momento=momento, motivo="El comercio cerró por duelo")

    e.pedido.refresh_from_db()
    assert e.pedido.estado == EstadoPedido.CANCELADO
    assert stock(e) == (50, 5)
    assert HistorialEstado.objects.latest("id").motivo == "El comercio cerró por duelo"


@pytest.mark.parametrize("motivo", [None, "", "   "], ids=["none", "vacio", "espacios"])
def test_rn11_despues_del_corte_sin_motivo_devuelve_400(e, motivo):
    with falla("RN-11", 400, contiene="Escribí el motivo"):
        cancelar(e, por=e.admin, momento=EN_EL_CORTE, motivo=motivo)

    e.pedido.refresh_from_db()
    assert e.pedido.estado == EstadoPedido.CONFIRMADO
    assert stock(e) == (46, 3)


def test_rn11_despues_del_corte_un_operador_recibe_403(e):
    with falla("RN-11", 403):
        cancelar(e, por=e.operador, momento=EN_EL_CORTE, motivo="Lo pidió por teléfono")

    assert stock(e) == (46, 3)


def test_rn11_despues_del_corte_el_cliente_recibe_409_rn03(e):
    with falla("RN-03", 409) as error:
        cancelar(e, momento=EN_EL_CORTE, motivo="Cerramos")

    assert error.value.detalle == (
        "Ya pasó el corte del pedido A-1001 (lunes 7/12 a las 18:00): ya no se puede "
        "cancelar. Si necesitás cancelarlo, comunicate con la distribuidora."
    )


def test_rn11_un_minuto_antes_del_corte_el_operador_cancela_sin_motivo(e):
    cancelar(e, por=e.operador, momento=ANTES_DEL_CORTE)

    e.pedido.refresh_from_db()
    assert e.pedido.estado == EstadoPedido.CANCELADO


def test_rn11_en_preparacion_aunque_falte_para_el_corte_solo_el_admin_con_motivo(e):
    poner_estado(e, EstadoPedido.EN_PREPARACION)

    with falla("RN-03", 409, contiene="está «En preparación»"):
        cancelar(e, momento=LUNES_10)
    with falla("RN-11", 403):
        cancelar(e, por=e.operador, momento=LUNES_10, motivo="x")
    with falla("RN-11", 400):
        cancelar(e, por=e.admin, momento=LUNES_10)
    assert stock(e) == (46, 3)

    cancelar(e, por=e.admin, momento=LUNES_10, motivo="Faltó mercadería")

    e.pedido.refresh_from_db()
    assert e.pedido.estado == EstadoPedido.CANCELADO
    assert stock(e) == (50, 5)
    cambio = HistorialEstado.objects.latest("id")
    assert (cambio.estado_anterior, cambio.motivo) == ("EN_PREPARACION", "Faltó mercadería")


@pytest.mark.parametrize(
    ("estado", "permitidos"),
    [
        (EstadoPedido.DESPACHADO, ["ENTREGADO", "NO_ENTREGADO"]),
        (EstadoPedido.ENTREGADO, []),
        (EstadoPedido.NO_ENTREGADO, []),
        (EstadoPedido.CANCELADO, []),
    ],
)
def test_rn10_despachado_o_final_no_se_cancela_409(e, estado, permitidos):
    poner_estado(e, estado)

    with falla("RN-10", 409) as error:
        cancelar(e, por=e.admin, momento=DESPUES_DEL_CORTE, motivo="Cerró")

    assert error.value.extra == {"estado_actual": estado, "permitidos": permitidos}
    assert stock(e) == (46, 3)
    assert HistorialEstado.objects.filter(pedido=e.pedido).count() == 1


def test_rn11_despachado_da_409_aun_antes_del_corte_y_para_el_cliente(e):
    poner_estado(e, EstadoPedido.DESPACHADO)

    with falla("RN-10", 409, contiene="está «Despachado»"):
        cancelar(e, momento=ANTES_DEL_CORTE)


# --- puede_modificar y puede_cancelar coinciden con los servicios ------------------------


class _Revertir(Exception):
    pass


def _se_puede(accion):
    """Corre `accion` y la revierte: True si las reglas la dejan, False si la rechazan."""
    try:
        with transaction.atomic():
            accion()
            raise _Revertir
    except _Revertir:
        return True
    except ReglaDeNegocioError:
        return False


def test_el_detalle_trae_el_minimo_de_la_zona_del_pedido_que_es_el_que_exige_rn01(e):
    # El comercio se muda a una zona con otro mínimo: el pedido sigue en Zona Norte.
    sur = ZonaFactory(nombre="Zona Sur", monto_minimo=Decimal("10000"))
    Cliente.objects.filter(pk=e.cliente.pk).update(zona=sur)
    e.pedido.refresh_from_db()

    detalle = PedidoSerializer(e.pedido, context={"ahora": LUNES_10, "usuario": e.usuario}).data

    assert (detalle["zona"], detalle["monto_minimo"]) == ("Zona Norte", "150000.00")
    # Y es el que se aplica: bajar de $150.000 se rechaza aunque la zona nueva pida $10.000.
    with falla("RN-01"):
        modificar(e, [item(e.yerba, 3)])


@pytest.mark.parametrize("momento", [LUNES_10, EN_EL_CORTE], ids=["antes", "en-el-corte"])
@pytest.mark.parametrize("estado", list(EstadoPedido))
@pytest.mark.parametrize("rol", ROLES)
def test_el_detalle_dice_lo_mismo_que_los_servicios(e, rol, estado, momento):
    poner_estado(e, estado)
    quien = usuario(e, rol)

    detalle = PedidoSerializer(e.pedido, context={"ahora": momento, "usuario": quien}).data

    puede_modificar = _se_puede(
        lambda: services.modificar_pedido(e.pedido, [item(e.yerba, 5)], quien, momento)
    )
    puede_cancelar = _se_puede(
        lambda: services.cancelar_pedido(e.pedido, quien, momento, motivo="Prueba")
    )
    assert (detalle["puede_modificar"], detalle["puede_cancelar"]) == (
        puede_modificar,
        puede_cancelar,
    )


@pytest.mark.parametrize(
    ("estado", "momento", "esperado"),
    [
        pytest.param("CONFIRMADO", LUNES_10, {Rol.CLIENTE, Rol.OPERADOR, Rol.ADMIN}, id="antes"),
        pytest.param("CONFIRMADO", EN_EL_CORTE, {Rol.ADMIN}, id="en-el-corte"),
        pytest.param("EN_PREPARACION", LUNES_10, {Rol.ADMIN}, id="en-preparacion"),
        pytest.param("DESPACHADO", LUNES_10, set(), id="despachado"),
        pytest.param("CANCELADO", LUNES_10, set(), id="cancelado"),
    ],
)
def test_puede_cancelar_por_rol(e, estado, momento, esperado):
    poner_estado(e, estado)

    pueden = {rol for rol in ROLES if services.puede_cancelarse(e.pedido, usuario(e, rol), momento)}

    assert pueden == esperado


# --- concurrencia ------------------------------------------------------------------------


def _en_paralelo(tareas, monkeypatch):
    """Corre las tareas a la vez y devuelve (resultados, errores de regla).

    Como en test_crear_pedido.py, una barrera fuerza la carrera: va en `llega_al_corte`,
    que las dos operaciones consultan después de leer el pedido y antes de guardar. Sin
    el bloqueo del pedido, las dos leen el mismo estado e ítems y siguen juntas; con el
    bloqueo, la segunda espera y lee lo que dejó la primera.
    """
    original = services.llega_al_corte
    punto_de_carrera = threading.Barrier(len(tareas), timeout=2)

    def en_carrera(*args, **kwargs):
        with suppress(threading.BrokenBarrierError):
            punto_de_carrera.wait()
        return original(*args, **kwargs)

    monkeypatch.setattr(services, "llega_al_corte", en_carrera)
    largada = threading.Barrier(len(tareas))
    resultados, errores, inesperados = [], [], []

    def correr(tarea):
        try:
            largada.wait()
            resultados.append(tarea())
        except ReglaDeNegocioError as error:
            errores.append(error)
        except BaseException as error:  # noqa: BLE001 - se reporta en el hilo principal
            inesperados.append(error)
        finally:
            connection.close()

    hilos = [threading.Thread(target=correr, args=(t,)) for t in tareas]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join(timeout=30)
    assert inesperados == []
    return resultados, errores


@pytest.mark.django_db(transaction=True)
def test_modificar_y_cancelar_el_mismo_pedido_a_la_vez(monkeypatch):
    e = preparar()

    resultados, errores = _en_paralelo(
        [
            lambda: modificar(e, [item(e.yerba, 10), item(e.aceite, 2)]),
            lambda: cancelar(e, por=e.operador),
        ],
        monkeypatch,
    )

    # Si modifica primero, la cancelación devuelve las cantidades nuevas; si cancela
    # primero, la modificación recibe 409. En los dos casos vuelve todo el stock.
    assert [(err.codigo, err.status_code) for err in errores] in ([], [("RN-03", 409)])
    assert len(resultados) + len(errores) == 2
    e.pedido.refresh_from_db()
    assert e.pedido.estado == EstadoPedido.CANCELADO
    assert stock(e) == (50, 5)
    assert ModificacionPedido.objects.count() == (0 if errores else 1)


@pytest.mark.django_db(transaction=True)
def test_dos_cancelaciones_del_mismo_pedido_a_la_vez_devuelven_el_stock_una_vez(monkeypatch):
    e = preparar()

    resultados, errores = _en_paralelo(
        [lambda: cancelar(e), lambda: cancelar(e, por=e.admin)], monkeypatch
    )

    assert len(resultados) == 1
    assert [(err.codigo, err.status_code) for err in errores] == [("RN-10", 409)]
    assert stock(e) == (50, 5)
    assert HistorialEstado.objects.filter(estado_nuevo=EstadoPedido.CANCELADO).count() == 1


# --- API ---------------------------------------------------------------------------------


@pytest.fixture
def ahora_lunes_10(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: LUNES_10)


def api_de(quien):
    api = APIClient()
    api.force_authenticate(quien)
    return api


def url_items(pedido):
    return reverse("pedido-items", args=[pedido.pk])


def url_cancelar(pedido):
    return reverse("pedido-cancelar", args=[pedido.pk])


def test_api_modificar_devuelve_el_detalle_con_la_modificacion(e, ahora_lunes_10):
    response = api_de(e.usuario).put(
        url_items(e.pedido), {"items": [item(e.yerba, 5)]}, format="json"
    )

    assert response.status_code == 200, response.data
    assert response.data["total"] == "192500.00"
    assert response.data["puede_modificar"] is True
    assert [(i["producto"], i["cantidad"]) for i in response.data["items"]] == [(e.yerba.pk, 5)]
    assert response.data["modificaciones"] == [
        {
            "fecha": "2026-12-07T10:00:00-03:00",
            "usuario": e.usuario.nombre,
            "total_anterior": "194000.00",
            "total_nuevo": "192500.00",
            "cambios": [
                {
                    "producto": e.yerba.pk,
                    "nombre": "Yerba Playadito 1 kg",
                    "antes": 4,
                    "despues": 5,
                },
                {
                    "producto": e.aceite.pk,
                    "nombre": "Aceite Cocinero 1,5 L",
                    "antes": 2,
                    "despues": 0,
                },
            ],
        }
    ]


def test_api_modificar_despues_del_corte_responde_409(e, monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: EN_EL_CORTE)

    response = api_de(e.admin).put(
        url_items(e.pedido), {"items": [item(e.yerba, 5)]}, format="json"
    )

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-03"


def test_api_modificar_pasandose_del_stock_responde_400_con_el_item(e, ahora_lunes_10):
    response = api_de(e.usuario).put(
        url_items(e.pedido), {"items": [item(e.yerba, 4), item(e.aceite, 6)]}, format="json"
    )

    assert response.status_code == 400
    assert response.data == {
        "codigo": "RN-06",
        "detalle": "Solo podés pedir hasta 5 bultos de Aceite Cocinero 1,5 L.",
        "item": e.aceite.pk,
    }


def test_api_modificar_sin_items_responde_400(e, ahora_lunes_10):
    response = api_de(e.usuario).put(url_items(e.pedido), {}, format="json")

    assert response.status_code == 400
    assert "items" in response.data


def test_api_un_cliente_no_ve_el_pedido_ajeno_al_modificar_ni_cancelar(e, ahora_lunes_10):
    otro = api_de(UsuarioFactory(rol=Rol.CLIENTE))

    assert otro.put(url_items(e.pedido), {"items": []}, format="json").status_code == 404
    assert otro.post(url_cancelar(e.pedido), {}, format="json").status_code == 404


def test_api_cancelar_devuelve_el_detalle_cancelado(e, ahora_lunes_10):
    response = api_de(e.usuario).post(
        url_cancelar(e.pedido), {"motivo": "Me equivoqué"}, format="json"
    )

    assert response.status_code == 200, response.data
    assert response.data["estado"] == "CANCELADO"
    assert (response.data["puede_modificar"], response.data["puede_cancelar"]) == (False, False)
    assert response.data["historial"][-1]["motivo"] == "Me equivoqué"
    assert stock(e) == (50, 5)


def test_api_cancelar_despues_del_corte_operador_403_admin_sin_motivo_400(e, monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: EN_EL_CORTE)

    operador = api_de(e.operador).post(url_cancelar(e.pedido), {"motivo": "x"}, format="json")
    sin_motivo = api_de(e.admin).post(url_cancelar(e.pedido), {}, format="json")
    con_motivo = api_de(e.admin).post(url_cancelar(e.pedido), {"motivo": "Cerró"}, format="json")

    assert (operador.status_code, operador.data["codigo"]) == (403, "RN-11")
    assert (sin_motivo.status_code, sin_motivo.data["codigo"]) == (400, "RN-11")
    assert con_motivo.status_code == 200, con_motivo.data


def test_api_cancelar_despachado_responde_409_con_estado_y_permitidos(e, ahora_lunes_10):
    poner_estado(e, EstadoPedido.DESPACHADO)

    response = api_de(e.admin).post(url_cancelar(e.pedido), {"motivo": "x"}, format="json")

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-10"
    assert response.data["estado_actual"] == "DESPACHADO"
    assert response.data["permitidos"] == ["ENTREGADO", "NO_ENTREGADO"]


def test_api_cancelar_con_motivo_muy_largo_responde_400(e, ahora_lunes_10):
    response = api_de(e.admin).post(url_cancelar(e.pedido), {"motivo": "x" * 501}, format="json")

    assert response.status_code == 400
    assert "motivo" in response.data


@pytest.mark.parametrize(
    ("rol", "puede_cancelar"),
    [(Rol.CLIENTE, False), (Rol.OPERADOR, False), (Rol.ADMIN, True)],
)
def test_api_el_detalle_despues_del_corte_depende_del_rol(e, monkeypatch, rol, puede_cancelar):
    monkeypatch.setattr(timezone, "now", lambda: EN_EL_CORTE)

    data = api_de(usuario(e, rol)).get(reverse("pedido-detail", args=[e.pedido.pk])).data

    assert (data["puede_modificar"], data["puede_cancelar"]) == (False, puede_cancelar)
