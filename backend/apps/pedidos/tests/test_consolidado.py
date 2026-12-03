"""Tests de HU-16 · consolidado de armado (RN-13): suma por producto, estados incluidos y
excluidos, filtros de fecha y zona, una hoja por zona, orden de las filas, consolidado
vacío, fecha por defecto, permisos y cantidad de consultas.

Escenario base: Zona Norte reparte martes y viernes; el consolidado mira el martes 8/12/2026.
"""

from datetime import date, datetime, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalogo.tests.factories import CategoriaFactory, ProductoFactory
from apps.clientes.models import DiaSemana
from apps.clientes.tests.factories import ClienteFactory, ZonaFactory
from apps.pedidos import selectors
from apps.pedidos.fechas import ZONA_HORARIA
from apps.pedidos.models import EstadoPedido
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import ItemPedidoFactory, PedidoFactory

pytestmark = pytest.mark.django_db

URL = reverse("pedido-consolidado")
MARTES = date(2026, 12, 8)
VIERNES = date(2026, 12, 11)
DOMINGO = date(2026, 12, 6)

INCLUIDOS = [EstadoPedido.CONFIRMADO, EstadoPedido.EN_PREPARACION]
EXCLUIDOS = [
    EstadoPedido.CANCELADO,
    EstadoPedido.DESPACHADO,
    EstadoPedido.ENTREGADO,
    EstadoPedido.NO_ENTREGADO,
]


def pedido(zona, *items, estado=EstadoPedido.CONFIRMADO, fecha=MARTES):
    """Un pedido de un comercio nuevo de `zona` con `items` = (producto, cantidad)."""
    nuevo = PedidoFactory(cliente=ClienteFactory(zona=zona), estado=estado, fecha_entrega=fecha)
    for producto, cantidad in items:
        ItemPedidoFactory(pedido=nuevo, producto=producto, cantidad=cantidad)
    return nuevo


def consolidado(**filtros):
    return selectors.consolidado_de_armado(**{"fecha": MARTES, **filtros})


def bultos_por_codigo(hoja):
    return {fila["codigo"]: fila["bultos"] for fila in hoja.filas}


def cba(fecha, hora):
    return datetime(fecha.year, fecha.month, fecha.day, hora, tzinfo=ZONA_HORARIA)


@pytest.fixture
def norte():
    return ZonaFactory(nombre="Norte")


@pytest.fixture
def sur():
    return ZonaFactory(nombre="Sur")


@pytest.fixture
def almacen():
    return CategoriaFactory(nombre="Almacén")


@pytest.fixture
def yerba(almacen):
    return ProductoFactory(codigo="YER-1", nombre="Yerba 1kg", categoria=almacen)


@pytest.fixture
def aceite(almacen):
    return ProductoFactory(codigo="ACE-1", nombre="Aceite 1,5l", categoria=almacen)


@pytest.fixture
def operador():
    return UsuarioFactory(rol=Rol.OPERADOR)


def api_de(usuario):
    api = APIClient()
    api.force_authenticate(usuario)
    return api


# --- RN-13: suma por producto -------------------------------------------------------------


def test_rn13_ejemplo_dos_pedidos_con_2_y_4_bultos_de_yerba_dan_6(norte, yerba):
    pedido(norte, (yerba, 2))
    pedido(norte, (yerba, 4))

    (hoja,) = consolidado(zona_id=norte.pk).zonas

    assert bultos_por_codigo(hoja) == {"YER-1": 6}


def test_rn13_suma_cada_producto_por_separado(norte, yerba, aceite):
    pedido(norte, (yerba, 2), (aceite, 1))
    pedido(norte, (yerba, 4), (aceite, 3))
    pedido(norte, (aceite, 5))

    (hoja,) = consolidado(zona_id=norte.pk).zonas

    assert bultos_por_codigo(hoja) == {"YER-1": 6, "ACE-1": 9}


@pytest.mark.parametrize("estado", INCLUIDOS)
def test_rn13_confirmado_y_en_preparacion_entran(norte, yerba, estado):
    pedido(norte, (yerba, 3), estado=estado)

    resultado = consolidado(zona_id=norte.pk)

    assert bultos_por_codigo(resultado.zonas[0]) == {"YER-1": 3}
    assert resultado.cantidad_pedidos == 1


@pytest.mark.parametrize("estado", EXCLUIDOS)
def test_rn13_cancelados_despachados_entregados_y_no_entregados_no_entran(norte, yerba, estado):
    pedido(norte, (yerba, 2))
    pedido(norte, (yerba, 50), estado=estado)

    resultado = consolidado(zona_id=norte.pk)

    assert bultos_por_codigo(resultado.zonas[0]) == {"YER-1": 2}
    assert (resultado.cantidad_pedidos, resultado.total_bultos) == (1, 2)


def test_rn13_excluye_otras_fechas(norte, yerba):
    pedido(norte, (yerba, 2))
    pedido(norte, (yerba, 7), fecha=VIERNES)
    pedido(norte, (yerba, 9), fecha=MARTES - timedelta(weeks=1))

    resultado = consolidado(zona_id=norte.pk)

    assert bultos_por_codigo(resultado.zonas[0]) == {"YER-1": 2}
    assert resultado.cantidad_pedidos == 1


def test_rn13_excluye_otras_zonas(norte, sur, yerba):
    pedido(norte, (yerba, 2))
    pedido(sur, (yerba, 7))

    resultado = consolidado(zona_id=norte.pk)

    assert [hoja.zona for hoja in resultado.zonas] == [norte]
    assert bultos_por_codigo(resultado.zonas[0]) == {"YER-1": 2}
    assert (resultado.cantidad_pedidos, resultado.total_bultos) == (1, 2)


def test_la_zona_es_la_copiada_en_el_pedido_no_la_actual_del_comercio(norte, sur, yerba):
    mudado = pedido(norte, (yerba, 2))
    mudado.cliente.zona = sur
    mudado.cliente.save()

    assert consolidado(zona_id=norte.pk).total_bultos == 2
    assert consolidado(zona_id=sur.pk).total_bultos == 0


def test_entran_productos_y_categorias_dados_de_baja(norte, yerba):
    # Si ya están en un pedido confirmado, hay que armarlos igual.
    pedido(norte, (yerba, 2))
    yerba.activo = False
    yerba.save()
    yerba.categoria.activo = False
    yerba.categoria.save()

    assert bultos_por_codigo(consolidado(zona_id=norte.pk).zonas[0]) == {"YER-1": 2}


# --- Vacío ---------------------------------------------------------------------------------


def test_rn13_vacio_con_zona_es_una_hoja_sin_filas(norte):
    resultado = consolidado(zona_id=norte.pk)

    assert [(hoja.zona, hoja.filas) for hoja in resultado.zonas] == [(norte, [])]
    assert (resultado.cantidad_pedidos, resultado.total_bultos) == (0, 0)
    assert (resultado.zonas[0].cantidad_pedidos, resultado.zonas[0].total_bultos) == (0, 0)


def test_rn13_vacio_sin_zona_no_trae_hojas(norte, sur):
    resultado = consolidado()

    assert resultado.zonas == []
    assert (resultado.cantidad_pedidos, resultado.total_bultos) == (0, 0)


def test_una_zona_con_solo_pedidos_excluidos_queda_vacia(norte, yerba):
    pedido(norte, (yerba, 2), estado=EstadoPedido.CANCELADO)

    assert consolidado().zonas == []
    assert consolidado(zona_id=norte.pk).zonas[0].filas == []


def test_una_zona_que_no_existe_no_trae_hojas(norte, yerba):
    pedido(norte, (yerba, 2))

    assert consolidado(zona_id=999_999).zonas == []


# --- Una hoja por zona ---------------------------------------------------------------------


def test_sin_zona_hay_una_hoja_por_zona_con_pedidos_ordenadas_por_nombre(norte, sur, yerba):
    ZonaFactory(nombre="Centro")  # sin pedidos: no imprime hoja
    pedido(sur, (yerba, 7))
    pedido(norte, (yerba, 2))
    pedido(norte, (yerba, 4))

    resultado = consolidado()

    assert [hoja.zona.nombre for hoja in resultado.zonas] == ["Norte", "Sur"]
    assert [bultos_por_codigo(hoja) for hoja in resultado.zonas] == [{"YER-1": 6}, {"YER-1": 7}]


def test_cada_hoja_tiene_sus_pedidos_y_bultos_y_el_total_suma_las_hojas(norte, sur, yerba, aceite):
    pedido(norte, (yerba, 2), (aceite, 1))  # dos ítems: sigue siendo un pedido
    pedido(norte, (yerba, 4))
    pedido(sur, (aceite, 5))

    resultado = consolidado()

    assert [(h.cantidad_pedidos, h.total_bultos) for h in resultado.zonas] == [(2, 7), (1, 5)]
    assert (resultado.cantidad_pedidos, resultado.total_bultos) == (3, 12)


def test_el_total_de_bultos_de_cada_hoja_es_la_suma_de_sus_filas(norte, yerba, aceite):
    pedido(norte, (yerba, 2), (aceite, 1))
    pedido(norte, (yerba, 4), (aceite, 8))
    pedido(norte, (aceite, 50), estado=EstadoPedido.CANCELADO)

    (hoja,) = consolidado(zona_id=norte.pk).zonas

    assert hoja.total_bultos == sum(fila["bultos"] for fila in hoja.filas) == 15


# --- Filas -----------------------------------------------------------------------------


def test_cada_fila_trae_codigo_nombre_presentacion_categoria_y_bultos(norte, almacen):
    fideos = ProductoFactory(
        codigo="FID-500", nombre="Fideos 500g", presentacion="Caja x20", categoria=almacen
    )
    pedido(norte, (fideos, 3))

    (hoja,) = consolidado(zona_id=norte.pk).zonas

    assert hoja.filas == [
        {
            "producto": fideos.pk,
            "codigo": "FID-500",
            "nombre": "Fideos 500g",
            "presentacion": "Caja x20",
            "categoria": "Almacén",
            "bultos": 3,
        }
    ]


def test_las_filas_van_por_categoria_y_nombre(norte, almacen):
    bebidas = CategoriaFactory(nombre="Bebidas")
    limpieza = CategoriaFactory(nombre="Limpieza")
    productos = [
        ProductoFactory(nombre="Lavandina", categoria=limpieza),
        ProductoFactory(nombre="Yerba", categoria=almacen),
        ProductoFactory(nombre="Agua", categoria=bebidas),
        ProductoFactory(nombre="Aceite", categoria=almacen),
        ProductoFactory(nombre="Detergente", categoria=limpieza),
    ]
    pedido(norte, *[(producto, 1) for producto in productos])

    (hoja,) = consolidado(zona_id=norte.pk).zonas

    assert [(fila["categoria"], fila["nombre"]) for fila in hoja.filas] == [
        ("Almacén", "Aceite"),
        ("Almacén", "Yerba"),
        ("Bebidas", "Agua"),
        ("Limpieza", "Detergente"),
        ("Limpieza", "Lavandina"),
    ]


def test_productos_con_el_mismo_nombre_son_filas_distintas(norte, almacen):
    # Dos presentaciones del mismo producto: se arman por separado.
    chica = ProductoFactory(nombre="Yerba", presentacion="Bulto x10", categoria=almacen)
    grande = ProductoFactory(nombre="Yerba", presentacion="Bulto x5", categoria=almacen)
    pedido(norte, (chica, 2), (grande, 3))

    (hoja,) = consolidado(zona_id=norte.pk).zonas

    assert [(fila["presentacion"], fila["bultos"]) for fila in hoja.filas] == [
        ("Bulto x10", 2),
        ("Bulto x5", 3),
    ]


# --- API ---------------------------------------------------------------------------------


def test_api_devuelve_las_hojas_con_sus_filas_y_totales(operador, norte, yerba):
    pedido(norte, (yerba, 2))
    pedido(norte, (yerba, 4))

    response = api_de(operador).get(URL, {"fecha": "2026-12-08"})

    assert response.status_code == 200
    assert response.json() == {
        "fecha": "2026-12-08",
        "zona": None,
        "cantidad_pedidos": 2,
        "total_bultos": 6,
        "zonas": [
            {
                "zona": {"id": norte.pk, "nombre": "Norte"},
                "cantidad_pedidos": 2,
                "total_bultos": 6,
                "filas": [
                    {
                        "producto": yerba.pk,
                        "codigo": "YER-1",
                        "nombre": "Yerba 1kg",
                        "presentacion": "Bulto x10",
                        "categoria": "Almacén",
                        "bultos": 6,
                    }
                ],
            }
        ],
    }


def test_api_con_zona_vacia_devuelve_la_hoja_sin_filas(operador, norte):
    response = api_de(operador).get(URL, {"fecha": "2026-12-08", "zona": norte.pk})

    datos = response.json()
    assert datos["zona"] == norte.pk
    assert datos["zonas"] == [
        {
            "zona": {"id": norte.pk, "nombre": "Norte"},
            "cantidad_pedidos": 0,
            "total_bultos": 0,
            "filas": [],
        }
    ]


def test_api_sin_fecha_usa_el_proximo_reparto(operador, norte, yerba, monkeypatch):
    pedido(norte, (yerba, 2))
    monkeypatch.setattr(timezone, "now", lambda: cba(DOMINGO, 10))

    datos = api_de(operador).get(URL).json()

    assert datos["fecha"] == "2026-12-08"
    assert datos["total_bultos"] == 2


def test_api_sin_fecha_y_con_zona_usa_el_reparto_de_esa_zona(operador, norte, monkeypatch):
    miercoles = ZonaFactory(dias_reparto=[DiaSemana.MIERCOLES])
    monkeypatch.setattr(timezone, "now", lambda: cba(MARTES, 10))

    response = api_de(operador).get(URL, {"zona": miercoles.pk})

    assert response.json()["fecha"] == "2026-12-09"


@pytest.mark.parametrize(
    ("filtros", "campo"),
    [
        ({"fecha": "8/12/2026"}, "fecha"),
        ({"zona": "norte"}, "zona"),
        ({"zona": "0"}, "zona"),
    ],
)
def test_api_filtros_invalidos_dan_400(operador, filtros, campo):
    response = api_de(operador).get(URL, filtros)

    assert response.status_code == 400
    assert campo in response.json()


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_api_admin_y_operador_ven_el_consolidado(rol, norte):
    response = api_de(UsuarioFactory(rol=rol)).get(URL, {"fecha": "2026-12-08"})

    assert response.status_code == 200


def test_api_un_cliente_recibe_403(norte):
    cliente = UsuarioFactory(rol=Rol.CLIENTE, cliente=ClienteFactory(zona=norte))

    assert api_de(cliente).get(URL).status_code == 403


def test_api_sin_sesion_recibe_401():
    assert APIClient().get(URL).status_code == 401


# --- Consultas ---------------------------------------------------------------------------


def _armar_muchos(cantidad):
    productos = ProductoFactory.create_batch(3)
    for numero in range(cantidad):
        zona = ZonaFactory()
        pedido(zona, *[(producto, numero + 1) for producto in productos])
        pedido(zona, (productos[0], 1), estado=EstadoPedido.CANCELADO)


@pytest.mark.parametrize("cantidad", [1, 12])
def test_el_consolidado_se_calcula_en_dos_consultas(cantidad):
    _armar_muchos(cantidad)

    with CaptureQueriesContext(connection) as consultas:
        resultado = consolidado()

    assert len(consultas) == 2
    assert len(resultado.zonas) == cantidad
    assert resultado.cantidad_pedidos == cantidad
    assert all("SUM(" in c["sql"].upper() for c in consultas.captured_queries)


@pytest.mark.parametrize(("filtros", "consultas"), [({"fecha": "2026-12-08"}, 2), ({}, 3)])
def test_api_cantidad_de_consultas_fija(operador, filtros, consultas, django_assert_num_queries):
    _armar_muchos(8)
    api = api_de(operador)

    with django_assert_num_queries(consultas):
        response = api.get(URL, filtros)

    assert response.status_code == 200
