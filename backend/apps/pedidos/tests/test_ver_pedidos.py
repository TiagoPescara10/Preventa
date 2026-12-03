"""Tests de HU-10 · ver pedidos: listado y detalle, visibilidad por rol (RN-12), orden,
filtros, paginación, si todavía se puede modificar (RN-03) y cantidad de consultas.
"""

from datetime import date, datetime, time
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.clientes.models import Cliente
from apps.clientes.tests.factories import ClienteFactory, ZonaFactory
from apps.pedidos import services
from apps.pedidos.fechas import ZONA_HORARIA
from apps.pedidos.models import EstadoPedido
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import (
    HistorialEstadoFactory,
    ItemPedidoFactory,
    ModificacionPedidoFactory,
    PedidoFactory,
)

pytestmark = pytest.mark.django_db

URL = reverse("pedido-list")
MARTES = date(2026, 12, 8)  # corte: lunes 7/12 a las 18:00 (zona de la factory)


def cba(dia, hora, minuto=0):
    return datetime(2026, 12, dia, hora, minuto, tzinfo=ZONA_HORARIA)


def detalle(pedido):
    return reverse("pedido-detail", args=[pedido.pk])


def api_de(usuario):
    api = APIClient()
    api.force_authenticate(usuario)
    return api


@pytest.fixture
def rosa():
    return ClienteFactory(nombre_fantasia="Almacén Doña Rosa", razon_social="Rosa Gómez S.R.L.")


@pytest.fixture
def pepe():
    return ClienteFactory(nombre_fantasia="Kiosco Pepe", razon_social="José Pérez")


@pytest.fixture
def api_rosa(rosa):
    return api_de(UsuarioFactory(rol=Rol.CLIENTE, cliente=rosa))


def numeros(response):
    return [p["numero"] for p in response.data["results"]]


# --- RN-12 · visibilidad por rol ------------------------------------------------------


def test_rn12_el_listado_de_un_cliente_solo_trae_los_suyos(api_rosa, rosa, pepe):
    PedidoFactory(cliente=rosa, numero="A-1001", fecha_entrega=date(2026, 12, 8))
    PedidoFactory(cliente=pepe, numero="A-1002")
    PedidoFactory(cliente=rosa, numero="A-1003", fecha_entrega=date(2026, 12, 11))

    response = api_rosa.get(URL)

    assert response.status_code == 200
    assert numeros(response) == ["A-1003", "A-1001"]
    assert response.data["count"] == 2


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_rn12_admin_y_operador_ven_los_pedidos_de_todos(rol, rosa, pepe):
    PedidoFactory(cliente=rosa, numero="A-1001")
    PedidoFactory(cliente=pepe, numero="A-1002")

    response = api_de(UsuarioFactory(rol=rol)).get(URL)

    assert numeros(response) == ["A-1002", "A-1001"]


def test_rn12_get_de_un_pedido_de_otro_cliente_devuelve_404(api_rosa, pepe):
    ajeno = PedidoFactory(cliente=pepe)

    response = api_rosa.get(detalle(ajeno))

    assert response.status_code == 404
    # Mismo 404 que un pedido que no existe: no revela que el ajeno existe.
    assert response.data == api_rosa.get(reverse("pedido-detail", args=[999_999])).data


def test_rn12_el_cliente_ve_el_detalle_de_su_pedido(api_rosa, rosa):
    propio = PedidoFactory(cliente=rosa, numero="A-1042")

    response = api_rosa.get(detalle(propio))

    assert response.status_code == 200
    assert response.data["numero"] == "A-1042"


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_rn12_admin_y_operador_ven_el_detalle_de_cualquier_pedido(rol, pepe):
    pedido = PedidoFactory(cliente=pepe)

    assert api_de(UsuarioFactory(rol=rol)).get(detalle(pedido)).status_code == 200


@pytest.mark.parametrize(
    "parametro",
    [
        pytest.param("cliente", id="cliente"),
        pytest.param("zona", id="zona"),
        pytest.param("search", id="search"),
    ],
)
def test_rn12_los_filtros_de_staff_que_manda_un_cliente_se_ignoran(api_rosa, rosa, pepe, parametro):
    PedidoFactory(cliente=rosa, numero="A-1001")
    ajeno = PedidoFactory(cliente=pepe, numero="A-1002")
    valor = {"cliente": pepe.pk, "zona": ajeno.zona_id, "search": "Pepe"}[parametro]

    response = api_rosa.get(URL, {parametro: valor})

    assert response.status_code == 200
    assert numeros(response) == ["A-1001"]


def test_rn12_un_cliente_sin_pedidos_ve_el_listado_vacio(api_rosa, pepe):
    PedidoFactory(cliente=pepe)

    response = api_rosa.get(URL)

    assert response.data["count"] == 0
    assert response.data["results"] == []


# --- formato del listado y orden ------------------------------------------------------


def test_cada_pedido_del_listado_trae_numero_fecha_estado_total_items_comercio_y_zona(
    api_rosa, rosa
):
    pedido = PedidoFactory(
        cliente=rosa, numero="A-1042", fecha_entrega=MARTES, total=Decimal("194000.00")
    )
    ItemPedidoFactory(pedido=pedido, cantidad=4, precio_unitario=Decimal("38500.00"))
    ItemPedidoFactory(pedido=pedido, cantidad=2, precio_unitario=Decimal("20000.00"))

    response = api_rosa.get(URL)

    assert response.data["results"] == [
        {
            "id": pedido.pk,
            "numero": "A-1042",
            "cliente": rosa.pk,
            "comercio": "Almacén Doña Rosa",
            "zona": rosa.zona.nombre,
            "fecha_entrega": "2026-12-08",
            "estado": "CONFIRMADO",
            "total": "194000.00",
            "cantidad_items": 2,
        }
    ]


def test_el_listado_va_del_mas_nuevo_al_mas_viejo_aunque_la_entrega_sea_anterior(api_rosa, rosa):
    # El viejo se confirmó primero pero es para una fecha posterior.
    PedidoFactory(cliente=rosa, numero="A-1001", fecha_entrega=date(2026, 12, 15))
    PedidoFactory(cliente=rosa, numero="A-1002", fecha_entrega=date(2026, 12, 8))
    PedidoFactory(cliente=rosa, numero="A-1003", fecha_entrega=date(2026, 12, 11))

    assert numeros(api_rosa.get(URL)) == ["A-1003", "A-1002", "A-1001"]


# --- filtros --------------------------------------------------------------------------


@pytest.fixture
def varios(rosa):
    """Pedidos de Doña Rosa en distintos estados y fechas (del 1 al 4, en orden)."""
    return {
        "martes": PedidoFactory(cliente=rosa, numero="A-1001", fecha_entrega=date(2026, 12, 8)),
        "viernes": PedidoFactory(
            cliente=rosa,
            numero="A-1002",
            fecha_entrega=date(2026, 12, 11),
            estado=EstadoPedido.EN_PREPARACION,
        ),
        "martes_siguiente": PedidoFactory(
            cliente=rosa,
            numero="A-1003",
            fecha_entrega=date(2026, 12, 15),
            estado=EstadoPedido.CANCELADO,
        ),
        "viernes_siguiente": PedidoFactory(
            cliente=rosa,
            numero="A-1004",
            fecha_entrega=date(2026, 12, 18),
            estado=EstadoPedido.ENTREGADO,
        ),
    }


@pytest.mark.parametrize(
    ("filtros", "esperados"),
    [
        pytest.param({"estado": "CONFIRMADO"}, ["A-1001"], id="estado"),
        pytest.param({"estado": "CANCELADO"}, ["A-1003"], id="estado-cancelado"),
        pytest.param(
            {"fecha_desde": "2026-12-11"}, ["A-1004", "A-1003", "A-1002"], id="desde-incluido"
        ),
        pytest.param({"fecha_hasta": "2026-12-11"}, ["A-1002", "A-1001"], id="hasta-incluido"),
        pytest.param(
            {"fecha_desde": "2026-12-09", "fecha_hasta": "2026-12-15"},
            ["A-1003", "A-1002"],
            id="rango",
        ),
        pytest.param(
            {"fecha_desde": "2026-12-11", "fecha_hasta": "2026-12-11"},
            ["A-1002"],
            id="rango-de-un-dia",
        ),
        pytest.param(
            {"estado": "EN_PREPARACION", "fecha_desde": "2026-12-12"},
            [],
            id="combinados-sin-resultado",
        ),
    ],
)
def test_filtros_por_estado_y_fecha_de_entrega(api_rosa, varios, filtros, esperados):
    response = api_rosa.get(URL, filtros)

    assert response.status_code == 200
    assert numeros(response) == esperados


@pytest.mark.parametrize(
    ("filtros", "campo"),
    [
        pytest.param({"estado": "PERDIDO"}, "estado", id="estado-inexistente"),
        pytest.param({"fecha_desde": "8/12/2026"}, "fecha_desde", id="fecha-mal-escrita"),
        pytest.param(
            {"fecha_desde": "2026-12-11", "fecha_hasta": "2026-12-08"},
            "fecha_hasta",
            id="hasta-antes-que-desde",
        ),
    ],
)
def test_filtros_invalidos_responden_400(api_rosa, filtros, campo):
    response = api_rosa.get(URL, filtros)

    assert response.status_code == 400
    assert campo in response.data


@pytest.fixture
def api_operador():
    return api_de(UsuarioFactory(rol=Rol.OPERADOR))


def test_admin_y_operador_filtran_por_zona(api_operador, rosa, pepe):
    sur = ZonaFactory(nombre="Zona Sur")
    PedidoFactory(cliente=rosa, numero="A-1001")
    PedidoFactory(cliente=pepe, zona=sur, numero="A-1002")

    assert numeros(api_operador.get(URL, {"zona": sur.pk})) == ["A-1002"]


def test_el_filtro_de_zona_usa_la_zona_copiada_en_el_pedido(api_operador, rosa):
    pedido = PedidoFactory(cliente=rosa, numero="A-1001")
    zona_del_pedido = pedido.zona_id
    Cliente.objects.filter(pk=rosa.pk).update(zona=ZonaFactory())

    assert numeros(api_operador.get(URL, {"zona": zona_del_pedido})) == ["A-1001"]


def test_admin_y_operador_filtran_por_cliente(api_operador, rosa, pepe):
    PedidoFactory(cliente=rosa, numero="A-1001")
    PedidoFactory(cliente=pepe, numero="A-1002")

    assert numeros(api_operador.get(URL, {"cliente": rosa.pk})) == ["A-1001"]


@pytest.mark.parametrize(
    ("busqueda", "esperados"),
    [
        pytest.param("A-1002", ["A-1002"], id="numero-completo"),
        pytest.param("1001", ["A-1001"], id="parte-del-numero"),
        pytest.param("doña rosa", ["A-1001"], id="nombre-sin-mayusculas"),
        pytest.param("PÉREZ", ["A-1002"], id="razon-social"),
        pytest.param("  kiosco ", ["A-1002"], id="con-espacios"),
        pytest.param("Supermercado", [], id="sin-resultados"),
        pytest.param("", ["A-1002", "A-1001"], id="vacia-no-filtra"),
        pytest.param("   ", ["A-1002", "A-1001"], id="solo-espacios-no-filtra"),
    ],
)
def test_admin_y_operador_buscan_por_numero_o_comercio(
    api_operador, rosa, pepe, busqueda, esperados
):
    PedidoFactory(cliente=rosa, numero="A-1001")
    PedidoFactory(cliente=pepe, numero="A-1002")

    assert numeros(api_operador.get(URL, {"search": busqueda})) == esperados


# --- paginación -----------------------------------------------------------------------


def test_el_listado_esta_paginado_de_a_20(api_rosa, rosa):
    for n in range(25):
        PedidoFactory(cliente=rosa, numero=f"A-{1001 + n}", fecha_entrega=date(2026, 1, 1 + n))

    primera = api_rosa.get(URL)
    segunda = api_rosa.get(URL, {"page": 2})

    assert primera.data["count"] == 25
    assert numeros(primera) == [f"A-{n}" for n in range(1025, 1005, -1)]
    assert primera.data["next"] is not None
    assert numeros(segunda) == [f"A-{n}" for n in range(1005, 1000, -1)]
    assert segunda.data["next"] is None


def test_el_tamano_de_pagina_se_puede_elegir(api_rosa, rosa):
    for n in range(5):
        PedidoFactory(cliente=rosa, numero=f"A-{1001 + n}", fecha_entrega=date(2026, 1, 1 + n))

    response = api_rosa.get(URL, {"page_size": 2, "page": 3})

    assert numeros(response) == ["A-1001"]


def test_una_pagina_que_no_existe_responde_404(api_rosa, rosa):
    PedidoFactory(cliente=rosa)

    assert api_rosa.get(URL, {"page": 5}).status_code == 404


# --- detalle --------------------------------------------------------------------------


def test_el_detalle_trae_items_historial_y_corte(api_rosa, rosa, monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: cba(7, 10))
    pedido = PedidoFactory(cliente=rosa, numero="A-1042", fecha_entrega=MARTES)
    item = ItemPedidoFactory(pedido=pedido, cantidad=3, precio_unitario=Decimal("38500.00"))
    operador = UsuarioFactory(rol=Rol.OPERADOR, nombre="Laura Operadora")
    HistorialEstadoFactory(pedido=pedido, fecha=cba(5, 9))
    HistorialEstadoFactory(
        pedido=pedido,
        estado_anterior=EstadoPedido.CONFIRMADO,
        estado_nuevo=EstadoPedido.CANCELADO,
        usuario=operador,
        fecha=cba(6, 11),
        motivo="El cliente llamó para cancelar",
    )

    response = api_rosa.get(detalle(pedido))

    assert response.data["items"] == [
        {
            "producto": item.producto_id,
            "codigo": item.producto.codigo,
            "nombre": item.producto.nombre,
            "presentacion": "Bulto x10",
            "cantidad": 3,
            "precio_unitario": "38500.00",
            "subtotal": "115500.00",
        }
    ]
    assert response.data["historial"] == [
        {
            "estado_anterior": None,
            "estado_nuevo": "CONFIRMADO",
            "usuario": pedido.creado_por.nombre,
            "fecha": "2026-12-05T09:00:00-03:00",
            "motivo": "",
        },
        {
            "estado_anterior": "CONFIRMADO",
            "estado_nuevo": "CANCELADO",
            "usuario": "Laura Operadora",
            "fecha": "2026-12-06T11:00:00-03:00",
            "motivo": "El cliente llamó para cancelar",
        },
    ]
    assert response.data["corte"] == "2026-12-07T18:00:00-03:00"
    assert response.data["comercio"] == "Almacén Doña Rosa"


def test_el_historial_sale_ordenado_por_fecha_aunque_se_haya_cargado_desordenado(api_rosa, rosa):
    pedido = PedidoFactory(cliente=rosa)
    HistorialEstadoFactory(
        pedido=pedido,
        estado_anterior=EstadoPedido.CONFIRMADO,
        estado_nuevo=EstadoPedido.EN_PREPARACION,
        fecha=cba(7, 20),
    )
    HistorialEstadoFactory(pedido=pedido, fecha=cba(7, 10))

    historial = api_rosa.get(detalle(pedido)).data["historial"]

    assert [h["estado_nuevo"] for h in historial] == ["CONFIRMADO", "EN_PREPARACION"]


# --- RN-03 · si todavía se puede modificar --------------------------------------------


@pytest.mark.parametrize(
    ("estado", "ahora", "puede"),
    [
        pytest.param(
            EstadoPedido.CONFIRMADO, cba(7, 17, 59), True, id="confirmado-antes-del-corte"
        ),
        pytest.param(EstadoPedido.CONFIRMADO, cba(7, 18, 0), False, id="confirmado-en-el-corte"),
        pytest.param(EstadoPedido.CONFIRMADO, cba(7, 18, 1), False, id="confirmado-despues"),
        pytest.param(EstadoPedido.EN_PREPARACION, cba(7, 10), False, id="en-preparacion-antes"),
        pytest.param(EstadoPedido.CANCELADO, cba(7, 10), False, id="cancelado-antes"),
        pytest.param(EstadoPedido.ENTREGADO, cba(9, 10), False, id="entregado"),
    ],
)
def test_rn03_puede_modificar_solo_si_esta_confirmado_y_antes_del_corte(
    api_rosa, rosa, monkeypatch, estado, ahora, puede
):
    pedido = PedidoFactory(cliente=rosa, fecha_entrega=MARTES, estado=estado)
    monkeypatch.setattr(timezone, "now", lambda: ahora)

    assert api_rosa.get(detalle(pedido)).data["puede_modificar"] is puede


def test_rn03_el_corte_usa_la_zona_copiada_en_el_pedido():
    zona_del_pedido = ZonaFactory(hora_corte=time(18, 0))
    pedido = PedidoFactory(zona=zona_del_pedido, fecha_entrega=MARTES)
    # El cliente se pasa a una zona con corte más temprano: el pedido no cambia.
    Cliente.objects.filter(pk=pedido.cliente_id).update(zona=ZonaFactory(hora_corte=time(9, 0)))
    pedido.refresh_from_db()

    assert services.puede_modificarse(pedido, cba(7, 17, 0)) is True


# --- consultas sin N+1 ----------------------------------------------------------------


def contar_consultas(api, url, params=None):
    with CaptureQueriesContext(connection) as consultas:
        response = api.get(url, params or {})
    assert response.status_code == 200
    return len(consultas)


@pytest.mark.parametrize("rol", [Rol.CLIENTE, Rol.OPERADOR])
def test_el_listado_hace_2_consultas_sin_importar_cuantos_pedidos_haya(rol, rosa):
    usuario = UsuarioFactory(rol=rol, cliente=rosa if rol == Rol.CLIENTE else None)
    api = api_de(usuario)
    PedidoFactory(cliente=rosa, numero="A-1")
    ItemPedidoFactory.create_batch(3, pedido__cliente=rosa)

    con_pocos = contar_consultas(api, URL)
    for _ in range(10):
        pedido = PedidoFactory(cliente=ClienteFactory() if rol != Rol.CLIENTE else rosa)
        ItemPedidoFactory.create_batch(2, pedido=pedido)
    con_muchos = contar_consultas(api, URL, {"search": ""})

    # Una para contar (paginación) y otra para la página con comercio y cantidad de ítems.
    assert con_pocos == con_muchos == 2


def test_el_detalle_hace_4_consultas_sin_importar_cuantos_items_historial_y_cambios_tenga(
    api_rosa, rosa
):
    chico = PedidoFactory(cliente=rosa)
    ItemPedidoFactory(pedido=chico)
    HistorialEstadoFactory(pedido=chico)
    grande = PedidoFactory(cliente=rosa)
    ItemPedidoFactory.create_batch(8, pedido=grande)
    HistorialEstadoFactory(pedido=grande)
    HistorialEstadoFactory(
        pedido=grande,
        estado_anterior=EstadoPedido.CONFIRMADO,
        estado_nuevo=EstadoPedido.EN_PREPARACION,
        usuario=UsuarioFactory(rol=Rol.OPERADOR),
    )

    ModificacionPedidoFactory.create_batch(3, pedido=grande)

    # Pedido con cliente y zona · ítems con producto · historial con usuario ·
    # modificaciones con usuario.
    assert contar_consultas(api_rosa, detalle(chico)) == 4
    assert contar_consultas(api_rosa, detalle(grande)) == 4
