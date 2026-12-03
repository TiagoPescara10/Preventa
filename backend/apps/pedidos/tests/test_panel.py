"""Tests de HU-15 · panel de pedidos del día: filtros (fecha, zona, estado), indicadores
(cantidad, monto, bultos, por estado), comercios que todavía no pidieron, fecha por
defecto (el próximo reparto), permisos y cantidad de consultas.

Escenario base: Zona Norte reparte martes y viernes; el panel mira el martes 8/12/2026.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalogo.tests.factories import ProductoFactory
from apps.clientes.models import DiaSemana
from apps.clientes.tests.factories import ClienteFactory, ZonaFactory
from apps.pedidos import selectors
from apps.pedidos.fechas import ZONA_HORARIA, hoy_en_cordoba, proximo_reparto
from apps.pedidos.models import EstadoPedido
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import ItemPedidoFactory, PedidoFactory

pytestmark = pytest.mark.django_db

URL = reverse("pedido-panel")
LISTADO = reverse("pedido-list")
MARTES = date(2026, 12, 8)
MIERCOLES = date(2026, 12, 9)
VIERNES = date(2026, 12, 11)
DOMINGO = date(2026, 12, 6)
LUNES = date(2026, 12, 7)

PREPARAN = [
    EstadoPedido.CONFIRMADO,
    EstadoPedido.EN_PREPARACION,
    EstadoPedido.DESPACHADO,
    EstadoPedido.ENTREGADO,
]
NO_SE_PREPARAN = [EstadoPedido.CANCELADO, EstadoPedido.NO_ENTREGADO]


def cba(fecha, hora, minuto=0):
    return datetime(fecha.year, fecha.month, fecha.day, hora, minuto, tzinfo=ZONA_HORARIA)


def pedido(cliente, *bultos, estado=EstadoPedido.CONFIRMADO, total="100000.00", fecha=MARTES):
    """Un pedido de `cliente` con un ítem por cada cantidad de `bultos`."""
    nuevo = PedidoFactory(cliente=cliente, estado=estado, total=Decimal(total), fecha_entrega=fecha)
    for cantidad in bultos:
        ItemPedidoFactory(pedido=nuevo, producto=ProductoFactory(), cantidad=cantidad)
    return nuevo


def panel(**filtros):
    return selectors.panel_de_pedidos(**{"fecha": MARTES, **filtros})


@pytest.fixture
def norte():
    return ZonaFactory(nombre="Norte")


@pytest.fixture
def sur():
    return ZonaFactory(nombre="Sur")


@pytest.fixture
def rosa(norte):
    return ClienteFactory(zona=norte, nombre_fantasia="Almacén Doña Rosa", telefono="0353 111")


@pytest.fixture
def pepe(norte):
    return ClienteFactory(zona=norte, nombre_fantasia="Kiosco Pepe", telefono="0353 222")


@pytest.fixture
def operador():
    return UsuarioFactory(rol=Rol.OPERADOR)


def api_de(usuario):
    api = APIClient()
    api.force_authenticate(usuario)
    return api


# --- Indicadores -------------------------------------------------------------------------


def test_bultos_suma_las_cantidades_de_todos_los_items_de_todos_los_pedidos(rosa, pepe):
    # El ejemplo de RN-13: 2 y 4 bultos dan 6; acá con más de un ítem por pedido.
    pedido(rosa, 2, 3)
    pedido(pepe, 4)

    assert panel().bultos == 9


def test_cantidad_y_monto_suman_los_pedidos_de_la_fecha(rosa, pepe):
    pedido(rosa, 1, total="150000.50")
    pedido(pepe, 1, total="200000.25")

    resultado = panel()

    assert resultado.cantidad_pedidos == 2
    assert resultado.monto_total == Decimal("350000.75")


@pytest.mark.parametrize("estado", PREPARAN)
def test_los_estados_que_se_preparan_cuentan_en_los_indicadores(rosa, estado):
    pedido(rosa, 5, estado=estado, total="160000.00")

    resultado = panel()

    assert (resultado.cantidad_pedidos, resultado.monto_total, resultado.bultos) == (
        1,
        Decimal("160000.00"),
        5,
    )


@pytest.mark.parametrize("estado", NO_SE_PREPARAN)
def test_cancelados_y_no_entregados_no_cuentan_en_los_indicadores(rosa, pepe, estado):
    pedido(rosa, 5, estado=estado, total="999999.00")
    pedido(pepe, 2, total="160000.00")

    resultado = panel()

    assert (resultado.cantidad_pedidos, resultado.monto_total, resultado.bultos) == (
        1,
        Decimal("160000.00"),
        2,
    )


def test_por_estado_cuenta_cada_estado_incluidos_los_que_no_se_preparan(norte):
    for estado, cantidad in [
        (EstadoPedido.CONFIRMADO, 3),
        (EstadoPedido.EN_PREPARACION, 2),
        (EstadoPedido.CANCELADO, 1),
        (EstadoPedido.NO_ENTREGADO, 1),
    ]:
        for _ in range(cantidad):
            pedido(ClienteFactory(zona=norte), 1, estado=estado)

    assert panel().por_estado == {
        EstadoPedido.CONFIRMADO: 3,
        EstadoPedido.EN_PREPARACION: 2,
        EstadoPedido.DESPACHADO: 0,
        EstadoPedido.ENTREGADO: 0,
        EstadoPedido.NO_ENTREGADO: 1,
        EstadoPedido.CANCELADO: 1,
    }


def test_sin_pedidos_los_indicadores_dan_cero(norte):
    resultado = panel()

    assert resultado.cantidad_pedidos == 0
    assert resultado.monto_total == Decimal("0.00")
    assert resultado.bultos == 0
    assert set(resultado.por_estado.values()) == {0}


def test_un_pedido_sin_items_no_rompe_los_bultos(rosa, pepe):
    pedido(rosa, total="100.00")
    pedido(pepe, 3)

    assert panel().bultos == 3


# --- Filtros -----------------------------------------------------------------------------


def test_fecha_solo_cuenta_los_pedidos_de_esa_fecha_de_entrega(rosa, pepe):
    pedido(rosa, 2, total="100.00")
    pedido(rosa, 7, total="700.00", fecha=VIERNES)
    pedido(pepe, 9, total="900.00", fecha=MARTES - timedelta(weeks=1))

    resultado = panel()

    assert (resultado.cantidad_pedidos, resultado.monto_total, resultado.bultos) == (
        1,
        Decimal("100.00"),
        2,
    )
    assert sum(resultado.por_estado.values()) == 1


def test_zona_solo_cuenta_los_pedidos_de_esa_zona(rosa, norte, sur):
    pedido(rosa, 2, total="100.00")
    pedido(ClienteFactory(zona=sur), 7, total="700.00")

    resultado = panel(zona_id=norte.pk)

    assert (resultado.cantidad_pedidos, resultado.monto_total, resultado.bultos) == (
        1,
        Decimal("100.00"),
        2,
    )
    assert sum(resultado.por_estado.values()) == 1


def test_sin_zona_cuenta_todas(rosa, sur):
    pedido(rosa, 2)
    pedido(ClienteFactory(zona=sur), 7)

    assert panel().bultos == 9


def test_la_zona_es_la_copiada_en_el_pedido_no_la_actual_del_comercio(rosa, norte, sur):
    pedido(rosa, 2)
    rosa.zona = sur  # el comercio se mudó después de pedir
    rosa.save()

    assert panel(zona_id=norte.pk).bultos == 2
    assert panel(zona_id=sur.pk).bultos == 0


def test_estado_filtra_cantidad_monto_y_bultos(rosa, pepe):
    pedido(rosa, 2, total="100.00")
    pedido(pepe, 7, estado=EstadoPedido.EN_PREPARACION, total="700.00")

    resultado = panel(estado=EstadoPedido.EN_PREPARACION)

    assert (resultado.cantidad_pedidos, resultado.monto_total, resultado.bultos) == (
        1,
        Decimal("700.00"),
        7,
    )


def test_estado_no_filtra_la_cantidad_por_estado(rosa, pepe):
    pedido(rosa, 2)
    pedido(pepe, 7, estado=EstadoPedido.EN_PREPARACION)

    por_estado = panel(estado=EstadoPedido.EN_PREPARACION).por_estado

    assert por_estado[EstadoPedido.CONFIRMADO] == 1
    assert por_estado[EstadoPedido.EN_PREPARACION] == 1


@pytest.mark.parametrize("estado", NO_SE_PREPARAN)
def test_filtrar_por_un_estado_que_no_se_prepara_da_cero(rosa, estado):
    pedido(rosa, 2, estado=estado)

    resultado = panel(estado=estado)

    assert (resultado.cantidad_pedidos, resultado.bultos) == (0, 0)
    assert resultado.por_estado[estado] == 1


# --- Comercios que todavía no pidieron ---------------------------------------------------


def nombres_sin_pedido(**filtros):
    return [c.nombre_fantasia for c in panel(**filtros).clientes_sin_pedido]


def test_trae_los_comercios_activos_de_la_zona_que_no_pidieron(rosa, pepe):
    pedido(rosa, 2)

    assert nombres_sin_pedido() == ["Kiosco Pepe"]


@pytest.mark.parametrize("estado", [*PREPARAN, EstadoPedido.NO_ENTREGADO])
def test_cualquier_pedido_no_cancelado_cuenta_como_que_pidio(rosa, estado):
    pedido(rosa, 2, estado=estado)

    assert nombres_sin_pedido() == []


def test_un_comercio_con_el_pedido_cancelado_todavia_no_pidio(rosa):
    pedido(rosa, 2, estado=EstadoPedido.CANCELADO)

    assert nombres_sin_pedido() == ["Almacén Doña Rosa"]


def test_un_pedido_de_otra_fecha_no_cuenta(rosa):
    pedido(rosa, 2, fecha=VIERNES)

    assert nombres_sin_pedido() == ["Almacén Doña Rosa"]


def test_no_trae_comercios_inactivos(rosa, pepe):
    pepe.activo = False
    pepe.save()

    assert nombres_sin_pedido() == ["Almacén Doña Rosa"]


def test_no_trae_comercios_de_zonas_que_no_reparten_ese_dia(rosa):
    lunes_y_miercoles = ZonaFactory(dias_reparto=[DiaSemana.LUNES, DiaSemana.MIERCOLES])
    ClienteFactory(zona=lunes_y_miercoles, nombre_fantasia="Despensa Mitre")

    assert nombres_sin_pedido() == ["Almacén Doña Rosa"]
    assert nombres_sin_pedido(fecha=MIERCOLES) == ["Despensa Mitre"]


def test_con_zona_solo_trae_los_de_esa_zona(rosa, norte, sur):
    ClienteFactory(zona=sur, nombre_fantasia="Autoservicio Sur")

    assert nombres_sin_pedido(zona_id=norte.pk) == ["Almacén Doña Rosa"]
    assert nombres_sin_pedido(zona_id=sur.pk) == ["Autoservicio Sur"]
    assert nombres_sin_pedido() == ["Almacén Doña Rosa", "Autoservicio Sur"]


def test_el_filtro_de_estado_no_cambia_quienes_no_pidieron(rosa, pepe):
    pedido(rosa, 2)

    assert nombres_sin_pedido(estado=EstadoPedido.EN_PREPARACION) == ["Kiosco Pepe"]


def test_vienen_ordenados_por_nombre_de_fantasia(norte):
    for nombre in ["Kiosco Zeta", "Almacén Ana", "Despensa Mitre"]:
        ClienteFactory(zona=norte, nombre_fantasia=nombre)

    assert nombres_sin_pedido() == ["Almacén Ana", "Despensa Mitre", "Kiosco Zeta"]


# --- Fecha por defecto: el próximo reparto -------------------------------------------------


@pytest.mark.parametrize(
    ("desde", "esperada"),
    [
        (MARTES, MARTES),  # hoy reparte: hoy
        (LUNES, MARTES),
        (MIERCOLES, VIERNES),
        (date(2026, 12, 12), date(2026, 12, 15)),  # sábado: el martes siguiente
    ],
    ids=["martes-hoy", "lunes-al-martes", "miercoles-al-viernes", "sabado-al-martes"],
)
def test_proximo_reparto_es_el_primer_dia_de_reparto_desde_hoy_incluido(desde, esperada):
    assert proximo_reparto([DiaSemana.MARTES, DiaSemana.VIERNES], desde) == esperada


def test_proximo_reparto_de_una_zona_de_un_solo_dia_puede_ser_en_seis_dias():
    assert proximo_reparto([DiaSemana.LUNES], MARTES) == date(2026, 12, 14)


def test_proximo_reparto_sin_dias_es_none():
    assert proximo_reparto([], MARTES) is None


def test_hoy_es_la_fecha_en_hora_de_cordoba():
    # 02:00 UTC del miércoles son las 23:00 del martes en Córdoba.
    momento = datetime(2026, 12, 9, 2, 0, tzinfo=UTC)

    assert hoy_en_cordoba(momento) == MARTES


def test_fecha_por_defecto_sin_zona_es_el_proximo_reparto_de_alguna_zona_activa(norte):
    ZonaFactory(dias_reparto=[DiaSemana.MIERCOLES])

    assert selectors.fecha_del_panel(cba(MIERCOLES, 9)) == MIERCOLES
    assert selectors.fecha_del_panel(cba(DOMINGO, 9)) == MARTES


def test_fecha_por_defecto_ignora_las_zonas_inactivas(norte):
    ZonaFactory(dias_reparto=[DiaSemana.MIERCOLES], activo=False)

    assert selectors.fecha_del_panel(cba(MIERCOLES, 9)) == VIERNES


def test_fecha_por_defecto_con_zona_es_el_proximo_reparto_de_esa_zona(norte):
    miercoles = ZonaFactory(dias_reparto=[DiaSemana.MIERCOLES])

    assert selectors.fecha_del_panel(cba(MIERCOLES, 9), norte.pk) == VIERNES
    assert selectors.fecha_del_panel(cba(MARTES, 9), miercoles.pk) == MIERCOLES


def test_fecha_por_defecto_usa_la_hora_de_cordoba(norte):
    # 01:00 UTC del miércoles es martes en Córdoba: el reparto de hoy, no el del viernes.
    momento = datetime(2026, 12, 9, 1, 0, tzinfo=UTC)

    assert selectors.fecha_del_panel(momento) == MARTES


def test_fecha_por_defecto_sin_dias_de_reparto_es_hoy():
    assert selectors.fecha_del_panel(cba(DOMINGO, 9)) == DOMINGO
    assert selectors.fecha_del_panel(cba(DOMINGO, 9), zona_id=999_999) == DOMINGO


# --- API ---------------------------------------------------------------------------------


def test_api_devuelve_filtros_indicadores_y_comercios_sin_pedido(operador, rosa, pepe, norte):
    pedido(rosa, 2, 4, total="160000.50")

    response = api_de(operador).get(URL, {"fecha": "2026-12-08", "zona": norte.pk})

    assert response.status_code == 200
    assert response.json() == {
        "fecha": "2026-12-08",
        "zona": norte.pk,
        "estado": None,
        "cantidad_pedidos": 1,
        "monto_total": "160000.50",
        "bultos": 6,
        "por_estado": {
            "CONFIRMADO": 1,
            "EN_PREPARACION": 0,
            "DESPACHADO": 0,
            "ENTREGADO": 0,
            "NO_ENTREGADO": 0,
            "CANCELADO": 0,
        },
        "clientes_sin_pedido": [
            {
                "id": pepe.pk,
                "nombre_fantasia": "Kiosco Pepe",
                "razon_social": pepe.razon_social,
                "telefono": "0353 222",
                "zona": "Norte",
            }
        ],
    }


def test_api_con_estado_lo_devuelve(operador, norte):
    response = api_de(operador).get(URL, {"fecha": "2026-12-08", "estado": "EN_PREPARACION"})

    assert response.json()["estado"] == "EN_PREPARACION"


def test_api_sin_fecha_usa_el_proximo_reparto(operador, norte, monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: cba(DOMINGO, 10))

    response = api_de(operador).get(URL)

    assert response.json()["fecha"] == "2026-12-08"


def test_api_sin_fecha_y_con_zona_usa_el_reparto_de_esa_zona(operador, norte, monkeypatch):
    miercoles = ZonaFactory(dias_reparto=[DiaSemana.MIERCOLES])
    monkeypatch.setattr(timezone, "now", lambda: cba(MARTES, 10))

    response = api_de(operador).get(URL, {"zona": miercoles.pk})

    assert response.json()["fecha"] == "2026-12-09"


@pytest.mark.parametrize(
    ("filtros", "campo"),
    [
        ({"fecha": "8/12/2026"}, "fecha"),
        ({"fecha": "2026-02-30"}, "fecha"),
        ({"zona": "norte"}, "zona"),
        ({"zona": "0"}, "zona"),
        ({"estado": "PERDIDO"}, "estado"),
    ],
)
def test_api_filtros_invalidos_dan_400(operador, filtros, campo):
    response = api_de(operador).get(URL, filtros)

    assert response.status_code == 400
    assert campo in response.json()


def test_api_estado_inexistente_explica_cual(operador):
    response = api_de(operador).get(URL, {"estado": "PERDIDO"})

    assert response.json()["estado"] == ["El estado «PERDIDO» no existe."]


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_api_admin_y_operador_ven_el_panel(rol, norte):
    response = api_de(UsuarioFactory(rol=rol)).get(URL, {"fecha": "2026-12-08"})

    assert response.status_code == 200


def test_api_un_cliente_recibe_403(rosa):
    response = api_de(UsuarioFactory(rol=Rol.CLIENTE, cliente=rosa)).get(URL)

    assert response.status_code == 403


def test_api_sin_sesion_recibe_401():
    assert APIClient().get(URL).status_code == 401


def test_la_tabla_del_panel_es_el_listado_con_los_mismos_filtros(operador, rosa, pepe, sur):
    # El panel no repite la tabla: el frontend pide el listado con la misma fecha y zona.
    incluidos = {pedido(rosa, 2).numero, pedido(pepe, 1, estado=EstadoPedido.CANCELADO).numero}
    pedido(rosa, 1, fecha=VIERNES)
    pedido(ClienteFactory(zona=sur), 1)
    api = api_de(operador)
    filtros = {"fecha": "2026-12-08", "zona": rosa.zona_id}

    tabla = api.get(
        LISTADO, {"fecha_desde": "2026-12-08", "fecha_hasta": "2026-12-08", "zona": rosa.zona_id}
    ).json()["results"]
    indicadores = api.get(URL, filtros).json()

    assert {fila["numero"] for fila in tabla} == incluidos
    assert sum(indicadores["por_estado"].values()) == len(tabla)


# --- Consultas ---------------------------------------------------------------------------


def _armar_muchos(norte, cantidad):
    for _ in range(cantidad):
        pedido(ClienteFactory(zona=norte), 1, 2, 3)
        ClienteFactory(zona=norte)  # sin pedido


@pytest.mark.parametrize("cantidad", [1, 15])
def test_los_indicadores_se_calculan_en_dos_consultas(norte, cantidad):
    _armar_muchos(norte, cantidad)

    with CaptureQueriesContext(connection) as consultas:
        resultado = panel(zona_id=norte.pk)
        sin_pedido = list(resultado.clientes_sin_pedido)
        zonas = [cliente.zona.nombre for cliente in sin_pedido]

    assert len(consultas) == 2
    assert resultado.bultos == 6 * cantidad
    assert len(sin_pedido) == len(zonas) == cantidad
    agregado = consultas.captured_queries[0]["sql"]
    assert "SUM(" in agregado.upper() and "COUNT(" in agregado.upper()


@pytest.mark.parametrize(("filtros", "consultas"), [({"fecha": "2026-12-08"}, 2), ({}, 3)])
def test_api_cantidad_de_consultas_fija(
    operador, norte, filtros, consultas, django_assert_num_queries
):
    _armar_muchos(norte, 10)
    api = api_de(operador)

    with django_assert_num_queries(consultas):
        response = api.get(URL, filtros)

    assert response.status_code == 200
