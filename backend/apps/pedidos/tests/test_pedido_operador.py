"""HU-11: ADMIN y OPERADOR cargan un pedido a nombre de un cliente (#68 y #69).

Las reglas en sí se prueban en test_crear_pedido.py. Acá se prueba que la API las aplica
exactamente igual cuando el pedido lo carga la distribuidora: misma respuesta que si lo
mandara el comercio, con la lista de precios del cliente elegido y registrando quién lo
cargó.
"""

from datetime import datetime
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalogo.models import ListaPrecios, Producto
from apps.catalogo.tests.factories import ListaPreciosFactory, PrecioFactory, ProductoFactory
from apps.clientes.models import Cliente
from apps.clientes.tests.factories import ClienteFactory
from apps.pedidos.fechas import ZONA_HORARIA
from apps.pedidos.models import Pedido
from apps.usuarios.models import Rol
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import PedidoFactory
from .test_crear_pedido import armar_escenario

pytestmark = pytest.mark.django_db

URL = reverse("pedido-list")
URL_ENTREGA = reverse("pedido-proxima-entrega")
LUNES_10 = datetime(2026, 12, 7, 10, 0, tzinfo=ZONA_HORARIA)
STAFF = [Rol.ADMIN, Rol.OPERADOR]


@pytest.fixture
def e(monkeypatch):
    # El servicio toma la hora actual: lunes 7/12 a las 10:00 (reparto martes 8/12).
    monkeypatch.setattr(timezone, "now", lambda: LUNES_10)
    escenario = armar_escenario()
    # Otra lista con otro precio para la yerba: el pedido tiene que usar la del cliente.
    mayorista = ListaPreciosFactory(nombre="Mayorista")
    PrecioFactory(lista=mayorista, producto=escenario.yerba, precio=Decimal("30000.00"))
    escenario.mayorista = mayorista
    return escenario


def cliente_api(usuario):
    api = APIClient()
    api.force_authenticate(usuario)
    return api


def post(api, items, **extra):
    return api.post(URL, {"items": items, **extra}, format="json")


@pytest.fixture(params=STAFF, ids=["admin", "operador"])
def staff(request):
    return UsuarioFactory(rol=request.param, nombre=f"{request.param.label} Prueba")


# --- crear a nombre de un cliente ---------------------------------------------------


def test_carga_el_pedido_del_cliente_con_su_lista_y_registra_quien_lo_cargo(e, staff):
    response = post(
        cliente_api(staff), [{"producto": e.yerba.pk, "cantidad": 4}], cliente=e.cliente.pk
    )

    assert response.status_code == 201, response.data
    pedido = Pedido.objects.get()
    assert pedido.cliente == e.cliente
    assert pedido.zona == e.zona
    assert pedido.creado_por == staff
    # Lista Minorista del cliente ($38.500), no la Mayorista ($30.000).
    assert pedido.items.get().precio_unitario == Decimal("38500.00")
    assert pedido.total == Decimal("154000.00")
    assert response.data["cliente"] == e.cliente.pk
    assert response.data["comercio"] == "Almacén Doña Rosa"
    assert response.data["historial"][0]["usuario"] == staff.nombre
    assert Producto.objects.get(pk=e.yerba.pk).stock_disponible == 46


def test_un_cliente_de_otra_lista_paga_los_precios_de_su_lista(e, staff):
    mayorista = ClienteFactory(zona=e.zona, lista_precios=e.mayorista)

    response = post(
        cliente_api(staff), [{"producto": e.yerba.pk, "cantidad": 5}], cliente=mayorista.pk
    )

    assert response.status_code == 201, response.data
    assert response.data["total"] == "150000.00"
    assert response.data["items"][0]["precio_unitario"] == "30000.00"


def test_el_cliente_ve_en_mis_pedidos_el_pedido_que_le_cargaron(e, staff):
    post(cliente_api(staff), [{"producto": e.yerba.pk, "cantidad": 4}], cliente=e.cliente.pk)

    response = cliente_api(e.usuario).get(URL)

    assert [p["numero"] for p in response.data["results"]] == ["A-1001"]


@pytest.mark.parametrize(
    ("valor", "mensaje"),
    [
        pytest.param(None, "Elegí el cliente del pedido.", id="null"),
        pytest.param(999999, "No existe el cliente 999999.", id="inexistente"),
        pytest.param("almacen", "El cliente tiene que ser un id.", id="texto"),
    ],
)
def test_el_cliente_es_obligatorio_y_valido_para_la_distribuidora(e, staff, valor, mensaje):
    response = post(cliente_api(staff), [{"producto": e.yerba.pk, "cantidad": 4}], cliente=valor)

    assert response.status_code == 400
    assert response.data["cliente"] == [mensaje]
    assert not Pedido.objects.exists()


def test_sin_cliente_responde_400(e, staff):
    response = post(cliente_api(staff), [{"producto": e.yerba.pk, "cantidad": 4}])

    assert response.status_code == 400
    assert response.data["cliente"] == ["Elegí el cliente del pedido."]
    assert Producto.objects.get(pk=e.yerba.pk).stock_disponible == 50


def test_el_cliente_no_elige_comercio_un_cliente_que_mande_se_ignora(e):
    ajeno = ClienteFactory(zona=e.zona, lista_precios=e.lista)

    response = post(
        cliente_api(e.usuario), [{"producto": e.yerba.pk, "cantidad": 4}], cliente=ajeno.pk
    )

    assert response.status_code == 201, response.data
    assert Pedido.objects.get().cliente == e.cliente
    assert not Pedido.objects.filter(cliente=ajeno).exists()


# --- las mismas reglas que si lo hiciera el cliente ---------------------------------


def _bajo_el_minimo(e):
    return [{"producto": e.yerba.pk, "cantidad": 3}]


def _sin_precio_en_su_lista(e):
    solo_mayorista = ProductoFactory(nombre="Fideos", stock_disponible=10)
    PrecioFactory(lista=e.mayorista, producto=solo_mayorista, precio=Decimal("50000.00"))
    return [{"producto": e.yerba.pk, "cantidad": 4}, {"producto": solo_mayorista.pk, "cantidad": 1}]


def _mas_que_el_stock(e):
    return [{"producto": e.yerba.pk, "cantidad": 4}, {"producto": e.aceite.pk, "cantidad": 6}]


def _cantidad_cero(e):
    return [{"producto": e.yerba.pk, "cantidad": 0}]


def _producto_inactivo(e):
    Producto.objects.filter(pk=e.aceite.pk).update(activo=False)
    return [{"producto": e.yerba.pk, "cantidad": 4}, {"producto": e.aceite.pk, "cantidad": 1}]


def _ya_tiene_pedido(e):
    PedidoFactory(cliente=e.cliente, fecha_entrega=LUNES_10.date().replace(day=8))
    return [{"producto": e.yerba.pk, "cantidad": 4}]


def _comercio_inactivo(e):
    Cliente.objects.filter(pk=e.cliente.pk).update(activo=False)
    return [{"producto": e.yerba.pk, "cantidad": 4}]


def _lista_inactiva(e):
    ListaPrecios.objects.filter(pk=e.lista.pk).update(activo=False)
    return [{"producto": e.yerba.pk, "cantidad": 4}]


@pytest.mark.parametrize(
    ("preparar", "status", "codigo"),
    [
        pytest.param(_bajo_el_minimo, 400, "RN-01", id="rn01-minimo"),
        pytest.param(_sin_precio_en_su_lista, 400, "RN-05", id="rn05-sin-precio-en-su-lista"),
        pytest.param(_mas_que_el_stock, 400, "RN-06", id="rn06-stock"),
        pytest.param(_cantidad_cero, 400, "RN-07", id="rn07-cantidad"),
        pytest.param(_producto_inactivo, 400, "RN-09", id="rn09-producto-inactivo"),
        pytest.param(_ya_tiene_pedido, 409, "RN-04", id="rn04-ya-tiene-pedido"),
        pytest.param(_comercio_inactivo, 403, "RN-09", id="rn09-comercio-inactivo"),
        pytest.param(_lista_inactiva, 403, "RN-09", id="rn09-lista-inactiva"),
    ],
)
def test_las_reglas_responden_igual_que_para_el_cliente(e, staff, preparar, status, codigo):
    items = preparar(e)
    pedidos_antes = Pedido.objects.count()
    # El usuario Cliente se recarga: force_authenticate guarda el comercio en memoria.
    usuario_cliente = type(e.usuario).objects.get(pk=e.usuario.pk)

    del_cliente = post(cliente_api(usuario_cliente), items)
    de_la_distribuidora = post(cliente_api(staff), items, cliente=e.cliente.pk)

    assert del_cliente.status_code == de_la_distribuidora.status_code == status
    assert de_la_distribuidora.data["codigo"] == codigo
    assert de_la_distribuidora.data == del_cliente.data
    assert Pedido.objects.count() == pedidos_antes
    assert Producto.objects.get(pk=e.yerba.pk).stock_disponible == 50


# --- próxima entrega del cliente elegido --------------------------------------------


def test_proxima_entrega_del_cliente_elegido(e, staff):
    pedido = PedidoFactory(
        cliente=e.cliente, numero="A-1042", fecha_entrega=LUNES_10.date().replace(day=8)
    )

    response = cliente_api(staff).get(URL_ENTREGA, {"cliente": e.cliente.pk})

    assert response.status_code == 200
    assert response.data == {
        "fecha_entrega": "2026-12-08",
        "corte": "2026-12-07T18:00:00-03:00",
        "zona": "Zona Norte",
        "monto_minimo": "150000.00",
        "pedido_existente": {"id": pedido.pk, "numero": "A-1042"},
    }


def test_proxima_entrega_sin_cliente_responde_400(e, staff):
    response = cliente_api(staff).get(URL_ENTREGA)

    assert response.status_code == 400
    assert response.data["cliente"] == ["Elegí el cliente del pedido."]


def test_proxima_entrega_de_un_cliente_inactivo_responde_403(e, staff):
    Cliente.objects.filter(pk=e.cliente.pk).update(activo=False)

    response = cliente_api(staff).get(URL_ENTREGA, {"cliente": e.cliente.pk})

    assert response.status_code == 403
    assert response.data["codigo"] == "RN-09"


def test_proxima_entrega_el_cliente_siempre_ve_la_suya(e):
    ajeno = ClienteFactory(lista_precios=e.lista)
    PedidoFactory(cliente=ajeno, fecha_entrega=LUNES_10.date().replace(day=8))

    response = cliente_api(e.usuario).get(URL_ENTREGA, {"cliente": ajeno.pk})

    assert response.status_code == 200
    assert response.data["zona"] == "Zona Norte"
    assert response.data["pedido_existente"] is None
