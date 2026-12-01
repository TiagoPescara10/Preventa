"""GET /api/v1/pedidos/proxima-entrega/: lo que el carrito avisa antes de confirmar."""

from datetime import date, datetime

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.clientes.models import Cliente
from apps.pedidos import services
from apps.pedidos.fechas import ZONA_HORARIA
from apps.pedidos.models import EstadoPedido
from apps.usuarios.models import Rol, Usuario
from apps.usuarios.tests.factories import UsuarioFactory

from .factories import PedidoFactory
from .test_crear_pedido import armar_escenario

pytestmark = pytest.mark.django_db

URL = reverse("pedido-proxima-entrega")
MARTES = date(2026, 12, 8)
VIERNES = date(2026, 12, 11)


def cba(dia, hora, minuto=0):
    return datetime(2026, 12, dia, hora, minuto, tzinfo=ZONA_HORARIA)


@pytest.fixture
def e():
    return armar_escenario()


@pytest.fixture
def ahora(monkeypatch):
    """Fija la hora actual; por defecto el lunes 7/12 a las 10:00."""

    def fijar(momento):
        monkeypatch.setattr(timezone, "now", lambda: momento)

    fijar(cba(7, 10))
    return fijar


@pytest.fixture
def api(e):
    cliente_api = APIClient()
    cliente_api.force_authenticate(e.usuario)
    return cliente_api


def test_devuelve_fecha_corte_zona_y_minimo(api, ahora):
    response = api.get(URL)

    assert response.status_code == 200
    assert response.data == {
        "fecha_entrega": "2026-12-08",
        "corte": "2026-12-07T18:00:00-03:00",
        "zona": "Zona Norte",
        "monto_minimo": "150000.00",
        "pedido_existente": None,
    }


@pytest.mark.parametrize(
    ("momento", "fecha", "corte"),
    [
        pytest.param(cba(7, 17, 59), "2026-12-08", "2026-12-07T18:00:00-03:00", id="antes"),
        pytest.param(cba(7, 18, 0), "2026-12-11", "2026-12-10T18:00:00-03:00", id="en-el-corte"),
        pytest.param(cba(12, 9, 0), "2026-12-15", "2026-12-14T18:00:00-03:00", id="sabado"),
    ],
)
def test_rn02_la_fecha_y_el_corte_se_calculan_con_la_hora_actual(api, ahora, momento, fecha, corte):
    ahora(momento)

    response = api.get(URL)

    assert (response.data["fecha_entrega"], response.data["corte"]) == (fecha, corte)


def test_rn04_avisa_el_pedido_que_ya_tiene_para_esa_fecha(api, ahora, e):
    pedido = PedidoFactory(cliente=e.cliente, numero="A-1042", fecha_entrega=MARTES)

    response = api.get(URL)

    assert response.data["pedido_existente"] == {"id": pedido.pk, "numero": "A-1042"}


@pytest.mark.parametrize(
    ("fecha", "estado"),
    [
        pytest.param(MARTES, EstadoPedido.CANCELADO, id="cancelado-misma-fecha"),
        pytest.param(VIERNES, EstadoPedido.CONFIRMADO, id="otra-fecha"),
    ],
)
def test_rn04_un_cancelado_u_otra_fecha_no_cuentan(api, ahora, e, fecha, estado):
    PedidoFactory(cliente=e.cliente, fecha_entrega=fecha, estado=estado)

    assert api.get(URL).data["pedido_existente"] is None


def test_rn04_el_pedido_de_otro_comercio_no_cuenta(api, ahora):
    PedidoFactory(fecha_entrega=MARTES)

    assert api.get(URL).data["pedido_existente"] is None


def test_rn09_un_comercio_inactivo_recibe_403(api, ahora, e):
    Cliente.objects.filter(pk=e.cliente.pk).update(activo=False)
    # force_authenticate guarda el usuario con su comercio en memoria: se recarga, como
    # pasa en cada request real.
    api.force_authenticate(Usuario.objects.get(pk=e.usuario.pk))

    response = api.get(URL)

    assert response.status_code == 403
    assert response.data["codigo"] == "RN-09"


def test_rn09_un_comercio_con_la_lista_inactiva_recibe_403(api, ahora, e):
    e.lista.desactivar()

    assert api.get(URL).status_code == 403


@pytest.mark.parametrize("rol", [Rol.ADMIN, Rol.OPERADOR])
def test_admin_y_operador_no_tienen_proxima_entrega(rol):
    api = APIClient()
    api.force_authenticate(UsuarioFactory(rol=rol))

    assert api.get(URL).status_code == 403


def test_el_servicio_coincide_con_lo_que_hace_crear_pedido(e):
    """La fecha avisada es la misma que asigna crear_pedido en el mismo momento."""
    momento = cba(10, 17, 30)

    entrega = services.proxima_entrega(e.cliente, momento)
    pedido = services.crear_pedido(
        cliente=e.cliente,
        items=[{"producto": e.yerba.pk, "cantidad": 4}],
        creado_por=e.usuario,
        momento=momento,
    )

    assert entrega.fecha_entrega == pedido.fecha_entrega == VIERNES
    assert services.proxima_entrega(e.cliente, momento).pedido_existente == pedido
