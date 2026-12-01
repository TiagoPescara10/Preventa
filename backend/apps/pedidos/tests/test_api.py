"""Tests de endpoints y permisos de pedidos.

Las reglas en sí se prueban en test_crear_pedido.py; acá se prueba que la API las
expone con el status, el código y el ítem correctos, y el formato de la respuesta.
"""

from datetime import datetime
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalogo.models import Producto
from apps.clientes.models import Cliente
from apps.clientes.tests.factories import ClienteFactory
from apps.pedidos.fechas import ZONA_HORARIA
from apps.pedidos.models import Pedido
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .test_crear_pedido import armar_escenario

pytestmark = pytest.mark.django_db

URL = reverse("pedido-list")
LUNES_10 = datetime(2026, 12, 7, 10, 0, tzinfo=ZONA_HORARIA)


@pytest.fixture
def e(monkeypatch):
    # El servicio toma la hora actual: se fija el lunes 7/12 a las 10:00 (reparto martes 8/12).
    monkeypatch.setattr(timezone, "now", lambda: LUNES_10)
    return armar_escenario()


@pytest.fixture
def api(e):
    cliente_api = APIClient()
    cliente_api.force_authenticate(e.usuario)
    return cliente_api


def post(api, items, **extra):
    return api.post(URL, {"items": items, **extra}, format="json")


def test_el_cliente_confirma_un_pedido_y_recibe_numero_fecha_corte_y_total(api, e):
    response = post(api, [{"producto": e.yerba.pk, "cantidad": 4}], observaciones="Por la tarde")

    assert response.status_code == 201, response.data
    pedido = Pedido.objects.get()
    assert response.data == {
        "id": pedido.pk,
        "numero": "A-1001",
        "cliente": e.cliente.pk,
        "comercio": "Almacén Doña Rosa",
        "fecha_entrega": "2026-12-08",
        "corte": "2026-12-07T18:00:00-03:00",
        "puede_modificar": True,
        "estado": "CONFIRMADO",
        "total": "154000.00",
        "observaciones": "Por la tarde",
        "items": [
            {
                "producto": e.yerba.pk,
                "codigo": e.yerba.codigo,
                "nombre": "Yerba Playadito 1 kg",
                "presentacion": "Bulto x10",
                "cantidad": 4,
                "precio_unitario": "38500.00",
                "subtotal": "154000.00",
            }
        ],
        "historial": [
            {
                "estado_anterior": None,
                "estado_nuevo": "CONFIRMADO",
                "usuario": e.usuario.nombre,
                "fecha": "2026-12-07T10:00:00-03:00",
                "motivo": "",
            }
        ],
    }


def test_el_pedido_es_del_comercio_del_usuario_aunque_mande_otro_cliente(api, e):
    ajeno = ClienteFactory()

    response = post(api, [{"producto": e.yerba.pk, "cantidad": 4}], cliente=ajeno.pk)

    assert response.status_code == 201
    pedido = Pedido.objects.get()
    assert pedido.cliente == e.cliente
    assert pedido.creado_por == e.usuario


def test_rn08_un_request_con_total_y_precios_adulterados_guarda_los_correctos(api, e):
    response = post(
        api,
        [{"producto": e.yerba.pk, "cantidad": 4, "precio_unitario": "1.00", "subtotal": "4.00"}],
        total="4.00",
    )

    assert response.status_code == 201
    assert response.data["total"] == "154000.00"
    assert response.data["items"][0]["precio_unitario"] == "38500.00"
    assert Pedido.objects.get().total == Decimal("154000.00")


@pytest.mark.parametrize(
    ("armar", "status", "codigo", "item"),
    [
        pytest.param(
            lambda e: [
                {"producto": e.yerba.pk, "cantidad": 4},
                {"producto": e.aceite.pk, "cantidad": 0},
            ],
            400,
            "RN-07",
            lambda e: e.aceite.pk,
            id="RN-07-cantidad-0",
        ),
        pytest.param(
            lambda e: [{"producto": e.yerba.pk, "cantidad": 4.5}],
            400,
            "RN-07",
            lambda e: e.yerba.pk,
            id="RN-07-cantidad-decimal",
        ),
        pytest.param(lambda e: [], 400, "RN-07", lambda e: None, id="RN-07-sin-items"),
        pytest.param(
            lambda e: [
                {"producto": e.yerba.pk, "cantidad": 4},
                {"producto": e.aceite.pk, "cantidad": 6},
            ],
            400,
            "RN-06",
            lambda e: e.aceite.pk,
            id="RN-06-sin-stock-suficiente",
        ),
        pytest.param(
            lambda e: [{"producto": e.yerba.pk, "cantidad": 3}],
            400,
            "RN-01",
            lambda e: None,
            id="RN-01",
        ),
        pytest.param(
            lambda e: [{"producto": 999_999, "cantidad": 1}],
            400,
            "RN-09",
            lambda e: 999_999,
            id="RN-09-producto-inexistente",
        ),
    ],
)
def test_los_errores_de_regla_responden_status_codigo_e_item(api, e, armar, status, codigo, item):
    """`item` es el id del producto de la línea con problema (o no viene si no hay)."""
    item = item(e)

    response = post(api, armar(e))

    assert response.status_code == status
    assert response.data["codigo"] == codigo
    assert response.data["detalle"]
    assert response.data.get("item") == item
    assert ("item" in response.data) is (item is not None)
    assert not Pedido.objects.exists()


def test_rn04_segundo_pedido_misma_fecha_responde_409_con_el_numero(api, e):
    post(api, [{"producto": e.yerba.pk, "cantidad": 4}])

    response = post(api, [{"producto": e.yerba.pk, "cantidad": 5}])

    assert response.status_code == 409
    assert response.data["codigo"] == "RN-04"
    assert "A-1001" in response.data["detalle"]


def test_rn09_un_comercio_inactivo_recibe_403_con_el_motivo(api, e):
    Cliente.objects.filter(pk=e.cliente.pk).update(activo=False)

    response = post(api, [{"producto": e.yerba.pk, "cantidad": 4}])

    assert response.status_code == 403
    assert response.data["codigo"] == "RN-09"
    assert "inactivo" in response.data["detalle"]


@pytest.mark.parametrize(
    ("body", "campo"),
    [
        pytest.param({}, "items", id="sin-items"),
        pytest.param({"items": "yerba"}, "items", id="items-no-es-lista"),
        pytest.param({"items": [{"cantidad": 1}]}, "items", id="item-sin-producto"),
        pytest.param(
            {"items": [{"producto": "yerba", "cantidad": 1}]}, "items", id="producto-no-numerico"
        ),
        pytest.param({"items": [{"producto": 1}]}, "items", id="item-sin-cantidad"),
        pytest.param(
            {"items": [], "observaciones": "x" * 501}, "observaciones", id="observaciones-largas"
        ),
    ],
)
def test_un_request_mal_formado_responde_400_por_campo(api, e, body, campo):
    response = api.post(URL, body, format="json")

    assert response.status_code == 400
    assert campo in response.data
    assert not Pedido.objects.exists()


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_admin_y_operador_todavia_no_crean_pedidos(e, rol):
    # Van en HU-11 (#68): crear a nombre de un cliente.
    api = APIClient()
    api.force_authenticate(UsuarioFactory(rol=rol))

    response = post(api, [{"producto": e.yerba.pk, "cantidad": 4}])

    assert response.status_code == 403
    assert not Pedido.objects.exists()
    assert Producto.objects.get(pk=e.yerba.pk).stock_disponible == 50


def test_un_usuario_inactivo_no_puede_crear_pedidos(e):
    e.usuario.is_active = False
    e.usuario.save()
    api = APIClient()
    api.force_authenticate(e.usuario)

    response = post(api, [{"producto": e.yerba.pk, "cantidad": 4}])

    assert response.status_code == 403


def test_sin_autenticacion_responde_401(e):
    response = APIClient().post(URL, {"items": []}, format="json")

    assert response.status_code == 401
