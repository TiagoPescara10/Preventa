"""Seguridad de login, refresh y logout (issue #94): defensa contra CSRF por origen,
límite de intentos del login y cookie del refresh según el entorno."""

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from config.settings.cookies import cookie_refresh
from core.seguridad import MENSAJE_ORIGEN

from .factories import UsuarioFactory

pytestmark = pytest.mark.django_db

PASSWORD = "Clave-segura-123"
FRONT = "http://localhost:5173"  # CSRF_TRUSTED_ORIGINS en config/settings/test.py
AJENO = "https://sitio-malicioso.example"


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def usuario():
    return UsuarioFactory(email="ana@example.com", password=PASSWORD)


def login(api, email="ana@example.com", password=PASSWORD, **headers):
    return api.post(
        reverse("auth-login"), {"email": email, "password": password}, format="json", **headers
    )


# --- defensa contra CSRF: origen del pedido --------------------------------------------


@pytest.mark.parametrize(
    "headers",
    [
        {"HTTP_ORIGIN": FRONT},
        {"HTTP_ORIGIN": f"{FRONT}/"[:-1].upper()},  # sin distinguir mayúsculas
        {"HTTP_ORIGIN": "http://testserver"},  # el propio origen de la API (Swagger)
        {"HTTP_REFERER": f"{FRONT}/login?volver=/pedidos"},  # sin Origin, vale el Referer
        {},  # sin Origin ni Referer: no es un navegador (curl, scripts)
    ],
    ids=["front", "mayusculas", "mismo-origen", "referer", "sin-headers"],
)
def test_login_acepta_el_front_el_mismo_origen_y_clientes_que_no_son_navegadores(
    api, usuario, headers
):
    respuesta = login(api, **headers)
    assert respuesta.status_code == 200
    assert "refresh_token" in respuesta.cookies


@pytest.mark.parametrize(
    "headers",
    [
        {"HTTP_ORIGIN": AJENO},
        {"HTTP_ORIGIN": "null"},
        {"HTTP_ORIGIN": "http://localhost:5174"},  # otro puerto es otro origen
        {"HTTP_REFERER": f"{AJENO}/trampa.html"},
        {"HTTP_ORIGIN": AJENO, "HTTP_REFERER": f"{FRONT}/"},  # manda el Origin
    ],
    ids=["ajeno", "null", "otro-puerto", "referer-ajeno", "origin-gana"],
)
def test_login_rechaza_otros_origenes_sin_tocar_la_cookie(api, usuario, headers):
    respuesta = login(api, **headers)
    assert respuesta.status_code == 403
    assert respuesta.json() == {"detail": MENSAJE_ORIGEN}
    assert "refresh_token" not in respuesta.cookies


def test_refresh_desde_otro_sitio_no_entrega_un_access_token(api, usuario):
    login(api, HTTP_ORIGIN=FRONT)  # deja la cookie en el cliente, como en el navegador

    ajeno = api.post(reverse("auth-refresh"), HTTP_ORIGIN=AJENO)
    propio = api.post(reverse("auth-refresh"), HTTP_ORIGIN=FRONT)

    assert ajeno.status_code == 403
    assert "access" not in ajeno.json()
    assert propio.status_code == 200
    assert "access" in propio.json()


def test_logout_desde_otro_sitio_no_cierra_la_sesion(api, usuario):
    login(api, HTTP_ORIGIN=FRONT)

    ajeno = api.post(reverse("auth-logout"), HTTP_ORIGIN=AJENO)

    assert ajeno.status_code == 403
    assert "refresh_token" not in ajeno.cookies  # no la borra
    # El refresh sigue sirviendo: no lo puso en la blacklist.
    assert api.post(reverse("auth-refresh"), HTTP_ORIGIN=FRONT).status_code == 200


def test_un_pedido_rechazado_por_origen_no_cuenta_como_intento(api, usuario):
    for _ in range(15):
        login(api, password="mal", HTTP_ORIGIN=AJENO)
    assert login(api, HTTP_ORIGIN=FRONT).status_code == 200


# --- límite de intentos del login ------------------------------------------------------


def test_once_intentos_con_el_mismo_email_dan_429_con_mensaje_y_retry_after(api, usuario):
    for _ in range(10):
        assert login(api, password="incorrecta").status_code == 401

    respuesta = login(api)  # aunque ahora la contraseña sea la correcta

    assert respuesta.status_code == 429
    assert respuesta.json()["detail"].startswith("Demasiados intentos de inicio de sesión.")
    assert "Probá de nuevo en" in respuesta.json()["detail"]
    assert "minuto" in respuesta.json()["detail"]
    assert int(respuesta["Retry-After"]) > 0
    assert "refresh_token" not in respuesta.cookies


def test_el_limite_por_email_no_distingue_mayusculas_ni_espacios(api, usuario):
    for i in range(10):
        email = " ANA@Example.com " if i % 2 else "ana@example.com"
        login(api, email=email, password="incorrecta")
    assert login(api, email="Ana@Example.COM").status_code == 429


def test_el_limite_de_un_email_no_bloquea_a_otro(api, usuario):
    UsuarioFactory(email="beto@example.com", password=PASSWORD)
    for _ in range(11):
        login(api, password="incorrecta")
    assert login(api, email="beto@example.com").status_code == 200


def test_veinte_intentos_desde_una_ip_con_emails_distintos_dan_429(api, usuario):
    for i in range(20):
        login(api, email=f"usuario{i}@example.com", REMOTE_ADDR="203.0.113.7")

    desde_la_misma = login(api, REMOTE_ADDR="203.0.113.7")
    desde_otra = login(api, REMOTE_ADDR="198.51.100.20")

    assert desde_la_misma.status_code == 429
    assert desde_la_misma.json()["detail"].startswith("Demasiados intentos")
    assert "segundo" in desde_la_misma.json()["detail"]
    assert desde_otra.status_code == 200


def test_el_limite_del_login_no_afecta_al_refresh(api, usuario):
    login(api)
    for _ in range(10):
        login(api, password="incorrecta")
    assert login(api).status_code == 429
    assert api.post(reverse("auth-refresh")).status_code == 200


# --- cookie del refresh según el entorno -----------------------------------------------


def test_en_local_la_cookie_es_lax_httponly_y_sin_secure(api, usuario):
    cookie = login(api).cookies["refresh_token"]
    assert cookie["samesite"] == "Lax"
    assert cookie["httponly"]
    assert not cookie["secure"]
    assert cookie["path"] == "/api/v1/auth/"


@override_settings(JWT_REFRESH_COOKIE=cookie_refresh(secure=True, samesite="None", max_age=600))
def test_entre_sitios_la_cookie_es_samesite_none_y_secure(api, usuario):
    cookie = login(api).cookies["refresh_token"]
    assert cookie["samesite"] == "None"
    assert cookie["secure"]
    assert cookie["max-age"] == 600

    borrada = api.post(reverse("auth-logout")).cookies["refresh_token"]
    assert borrada.value == ""
    assert borrada["samesite"] == "None"
    assert borrada["secure"]  # si no, el navegador ignoraría el borrado


@override_settings(JWT_REFRESH_COOKIE=cookie_refresh(secure=True, samesite="Lax", max_age=600))
def test_en_produccion_con_proxy_la_cookie_es_lax_y_secure(api, usuario):
    cookie = login(api).cookies["refresh_token"]
    assert cookie["samesite"] == "Lax"
    assert cookie["secure"]


@pytest.mark.parametrize(("escrito", "esperado"), [("lax", "Lax"), (" STRICT ", "Strict")])
def test_cookie_refresh_normaliza_samesite(escrito, esperado):
    assert cookie_refresh(secure=False, samesite=escrito, max_age=1)["SAMESITE"] == esperado


def test_cookie_refresh_rechaza_samesite_none_sin_secure():
    with pytest.raises(ImproperlyConfigured, match="tiene que ser Secure"):
        cookie_refresh(secure=False, samesite="None", max_age=1)


def test_cookie_refresh_rechaza_un_samesite_desconocido():
    with pytest.raises(ImproperlyConfigured, match="no es válido"):
        cookie_refresh(secure=True, samesite="Ninguno", max_age=1)
