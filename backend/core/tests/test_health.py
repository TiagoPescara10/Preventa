"""Chequeos de vida (issue #99).

- GET /api/v1/health/: el health check de Render. Liviano, sin tocar la base: si la base
  tarda o está pausada, Render no tiene que reiniciar la API.
- GET /api/v1/health/db/: lo llama UptimeRobot cada 5 minutos. Hace una consulta mínima
  para que la base de Supabase registre actividad, no devuelve datos y tiene su propio
  límite de pedidos.
"""

import logging
import re
from unittest import mock

import pytest
from django.db import OperationalError
from django.urls import reverse
from rest_framework.settings import api_settings
from rest_framework.test import APIClient

from core.views import DETALLE_BASE_CAIDA

URL = "/api/v1/health/"
URL_DB = "/api/v1/health/db/"
# La clase que usa la vista para la consulta mínima.
RECORDER = "core.views.MigrationRecorder"


@pytest.fixture
def tasas(monkeypatch):
    """Cambia las tasas del chequeo de la base solo para un test."""
    from rest_framework.throttling import SimpleRateThrottle

    def aplicar(**cambios):
        monkeypatch.setattr(
            SimpleRateThrottle,
            "THROTTLE_RATES",
            {**SimpleRateThrottle.THROTTLE_RATES, **cambios},
        )

    return aplicar


# --- /api/v1/health/ ----------------------------------------------------------------------


def test_las_rutas_son_las_que_usan_render_y_uptimerobot():
    assert reverse("health") == URL
    assert reverse("health-db") == URL_DB


@pytest.mark.django_db
def test_health_responde_ok_sin_autenticacion():
    response = APIClient().get(URL)

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.django_db
def test_health_no_consulta_la_base(django_assert_num_queries):
    with django_assert_num_queries(0):
        assert APIClient().get(URL).status_code == 200


@pytest.mark.django_db
def test_health_no_consulta_la_base_aunque_venga_un_token(django_assert_num_queries):
    """Con un header Authorization, la autenticación JWT buscaría al usuario en la base."""
    cliente = APIClient(HTTP_AUTHORIZATION="Bearer cualquier-cosa")
    with django_assert_num_queries(0):
        assert cliente.get(URL).status_code == 200


def test_health_responde_aunque_la_base_no_este_disponible():
    """Sin marca django_db: cualquier consulta a la base haría fallar el test."""
    assert APIClient().get(URL).status_code == 200


@pytest.mark.django_db
def test_health_no_tiene_limite_de_pedidos():
    """Render lo llama seguido: un 429 haría que reinicie la API."""
    cliente = APIClient()
    assert all(cliente.get(URL).status_code == 200 for _ in range(40))


# --- /api/v1/health/db/ -------------------------------------------------------------------


@pytest.mark.django_db
def test_health_db_responde_ok_sin_autenticacion():
    response = APIClient().get(URL_DB)

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "base": "ok"}


@pytest.mark.django_db
def test_health_db_hace_una_sola_consulta_a_la_base(django_assert_num_queries):
    """Una consulta mínima, aunque venga un token (no busca al usuario)."""
    cliente = APIClient(HTTP_AUTHORIZATION="Bearer cualquier-cosa")
    with django_assert_num_queries(1) as consultas:
        assert cliente.get(URL_DB).status_code == 200

    sql = consultas.captured_queries[0]["sql"]
    assert "django_migrations" in sql
    assert "LIMIT 1" in sql


@pytest.mark.django_db
def test_health_db_no_devuelve_datos_de_la_base():
    respuesta = APIClient().get(URL_DB)

    assert set(respuesta.json()) == {"status", "base"}
    assert "migration" not in respuesta.content.decode().lower()


@pytest.mark.django_db
def test_health_db_responde_503_sin_detalles_si_la_base_falla(caplog):
    interno = 'connection to server at "db.ejemplo.supabase.co" failed: password'
    with (
        mock.patch(RECORDER) as recorder,
        caplog.at_level(logging.ERROR, logger="core.views"),
    ):
        recorder.return_value.migration_qs.exists.side_effect = OperationalError(interno)
        respuesta = APIClient().get(URL_DB)

    assert respuesta.status_code == 503
    assert respuesta.json() == {"detail": DETALLE_BASE_CAIDA}
    assert "supabase" not in respuesta.content.decode()
    # El motivo queda en el log del servidor.
    assert interno in caplog.text


@pytest.mark.django_db
def test_health_db_tiene_limite_por_ip(tasas):
    tasas(health_db_ip="3/min", health_db_total="100/min")
    cliente = APIClient()

    codigos = [cliente.get(URL_DB).status_code for _ in range(4)]

    assert codigos == [200, 200, 200, 429]


@pytest.mark.django_db
def test_el_limite_por_ip_no_afecta_a_otra_ip(tasas):
    tasas(health_db_ip="1/min", health_db_total="100/min")
    assert APIClient(REMOTE_ADDR="10.0.0.1").get(URL_DB).status_code == 200
    assert APIClient(REMOTE_ADDR="10.0.0.1").get(URL_DB).status_code == 429

    assert APIClient(REMOTE_ADDR="10.0.0.2").get(URL_DB).status_code == 200


@pytest.mark.django_db
def test_health_db_tiene_un_limite_total_para_todas_las_ips(tasas):
    """Cambiar de IP (o falsear X-Forwarded-For) no saltea el techo total."""
    tasas(health_db_ip="100/min", health_db_total="2/min")
    ips = ["10.0.0.1", "10.0.0.2", "10.0.0.3"]

    codigos = [APIClient(REMOTE_ADDR=ip).get(URL_DB).status_code for ip in ips]

    assert codigos == [200, 200, 429]


@pytest.mark.django_db
def test_pasado_el_limite_no_consulta_la_base_y_dice_cuanto_esperar(tasas):
    tasas(health_db_ip="1/min", health_db_total="100/min")
    cliente = APIClient()
    cliente.get(URL_DB)

    with mock.patch(RECORDER) as recorder:
        respuesta = cliente.get(URL_DB)

    assert respuesta.status_code == 429
    recorder.assert_not_called()
    espera = int(respuesta["Retry-After"])
    assert 0 < espera <= 60
    assert respuesta.json() == {
        "detail": f"Demasiados chequeos de la base. Probá de nuevo en {espera} segundos."
    }


@pytest.mark.django_db
def test_el_429_coincide_con_el_ejemplo_de_swagger(tasas):
    from drf_spectacular.generators import SchemaGenerator

    tasas(health_db_ip="1/min", health_db_total="100/min")
    cliente = APIClient()
    cliente.get(URL_DB)
    respuesta = cliente.get(URL_DB)

    esquema = SchemaGenerator().get_schema(request=None, public=True)
    ejemplos = esquema["paths"][URL_DB]["get"]["responses"]["429"]["content"]
    (ejemplo,) = ejemplos["application/json"]["examples"].values()
    # Mismo formato; la espera cambia según cuándo se llama.
    patron = r"Probá de nuevo en \d+ segundos\."
    assert re.sub(patron, "", respuesta.json()["detail"]) == re.sub(
        patron, "", ejemplo["value"]["detail"]
    )


def test_las_tasas_de_produccion_dejan_pasar_a_uptimerobot():
    """UptimeRobot llama una vez cada 5 minutos: los dos límites quedan muy por encima."""
    tasas = api_settings.DEFAULT_THROTTLE_RATES
    assert tasas["health_db_ip"] == "6/min"
    assert tasas["health_db_total"] == "30/min"
