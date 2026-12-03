"""Las respuestas de error no muestran trazas ni datos internos (issue #94)."""

import pytest
from django.test import Client, override_settings
from django.urls import path
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny

SECRETO = "contraseña-de-la-base-xyz"


@api_view(["GET"])
@permission_classes([AllowAny])
def explota(request):
    raise RuntimeError(f"Fallo interno con {SECRETO} en /srv/app/settings.py")


urlpatterns = [path("explota/", explota)]
handler404 = "core.views.no_encontrado"
handler500 = "core.views.error_interno"


@pytest.fixture
def cliente():
    # Como en producción: la excepción no se propaga al test, Django arma la respuesta.
    return Client(raise_request_exception=False)


@override_settings(DEBUG=False, ROOT_URLCONF=__name__)
def test_un_error_inesperado_responde_500_en_json_sin_traza(cliente, caplog):
    respuesta = cliente.get("/explota/")

    assert respuesta.status_code == 500
    assert respuesta["Content-Type"] == "application/json"
    assert respuesta.json() == {
        "detail": "Ocurrió un error en el servidor. Intentá de nuevo en unos minutos."
    }
    cuerpo = respuesta.content.decode()
    for interno in (SECRETO, "Traceback", "RuntimeError", "settings.py"):
        assert interno not in cuerpo
    # El detalle queda en el log del servidor.
    assert SECRETO in caplog.text


@override_settings(DEBUG=False)
def test_una_ruta_inexistente_responde_404_en_json(cliente):
    respuesta = cliente.get("/api/v1/no-existe/")

    assert respuesta.status_code == 404
    assert respuesta.json() == {"detail": "No encontrado."}
    assert "urlpatterns" not in respuesta.content.decode()


@override_settings(DEBUG=False)
def test_un_host_no_permitido_no_muestra_la_configuracion(cliente):
    respuesta = cliente.get("/api/v1/health/", HTTP_HOST="atacante.example")

    assert respuesta.status_code == 400
    assert "ALLOWED_HOSTS" not in respuesta.content.decode()
