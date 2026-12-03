"""Settings de producción (issue #94). Se cargan en un proceso aparte, con variables de
entorno explícitas, porque los settings se leen una sola vez al arrancar."""

import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
FRONT = "https://preventa.example"
API = "preventa-api.example"


def entorno(**cambios) -> dict:
    """Variables de un deploy válido. Se pasan todas explícitas: el .env local (si hay)
    no pisa las que ya están definidas."""
    env = {
        **os.environ,
        "DJANGO_SETTINGS_MODULE": "config.settings.prod",
        "SECRET_KEY": secrets.token_urlsafe(50),
        "DATABASE_URL": "postgres://usuario:clave@localhost:5432/preventa",
        "ALLOWED_HOSTS": API,
        "CSRF_TRUSTED_ORIGINS": FRONT,
        "CORS_ALLOWED_ORIGINS": "",
        "DEBUG": "True",  # producción lo ignora
        "JWT_REFRESH_COOKIE_SAMESITE": "Lax",
    }
    env.update(cambios)
    return env


def cargar(**cambios) -> subprocess.CompletedProcess:
    codigo = (
        "import json\n"
        "from config.settings import prod as s\n"
        "print(json.dumps({k: getattr(s, k) for k in dir(s) if k.isupper()}, default=str))\n"
    )
    return subprocess.run(
        [sys.executable, "-c", codigo],
        cwd=BACKEND,
        env=entorno(**cambios),
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture(scope="module")
def prod():
    resultado = cargar()
    assert resultado.returncode == 0, resultado.stderr
    return json.loads(resultado.stdout)


def test_debug_siempre_apagado_aunque_el_entorno_diga_lo_contrario(prod):
    assert prod["DEBUG"] is False


def test_hosts_y_origenes_salen_del_entorno(prod):
    assert prod["ALLOWED_HOSTS"] == [API]
    assert prod["CSRF_TRUSTED_ORIGINS"] == [FRONT]
    assert prod["CORS_ALLOWED_ORIGINS"] == []  # con el proxy de Vercel no hace falta CORS


def test_https_hsts_y_headers_de_seguridad(prod):
    assert prod["SECURE_PROXY_SSL_HEADER"] == ["HTTP_X_FORWARDED_PROTO", "https"]
    assert prod["SECURE_SSL_REDIRECT"] is True
    assert prod["SECURE_REDIRECT_EXEMPT"] == [r"^api/v1/health/$"]
    assert prod["SECURE_HSTS_SECONDS"] >= 60 * 60 * 24 * 180
    assert prod["SECURE_HSTS_INCLUDE_SUBDOMAINS"] is True
    assert prod["SESSION_COOKIE_SECURE"] is True
    assert prod["CSRF_COOKIE_SECURE"] is True
    assert prod["SECURE_CONTENT_TYPE_NOSNIFF"] is True
    assert prod["SECURE_REFERRER_POLICY"] == "same-origin"
    assert prod["X_FRAME_OPTIONS"] == "DENY"


def test_la_cookie_del_refresh_es_secure_aunque_el_entorno_diga_lo_contrario(prod):
    cookie = prod["JWT_REFRESH_COOKIE"]
    assert cookie["SECURE"] is True
    assert cookie["HTTPONLY"] is True
    assert cookie["SAMESITE"] == "Lax"


def test_la_cookie_puede_ir_entre_sitios_con_samesite_none():
    resultado = cargar(JWT_REFRESH_COOKIE_SAMESITE="None")
    assert resultado.returncode == 0, resultado.stderr
    cookie = json.loads(resultado.stdout)["JWT_REFRESH_COOKIE"]
    assert (cookie["SAMESITE"], cookie["SECURE"]) == ("None", True)


def test_api_solo_json_throttling_compartido_y_proxies(prod):
    assert prod["REST_FRAMEWORK"]["DEFAULT_RENDERER_CLASSES"] == [
        "rest_framework.renderers.JSONRenderer"
    ]
    assert prod["REST_FRAMEWORK"]["NUM_PROXIES"] == 2
    assert set(prod["REST_FRAMEWORK"]["DEFAULT_THROTTLE_RATES"]) == {
        "login_ip",
        "login_email",
        "health_db_ip",
        "health_db_total",
    }
    assert prod["CACHES"]["default"]["BACKEND"].endswith("DatabaseCache")


@pytest.mark.parametrize(
    ("variable", "mensaje"),
    [
        ("ALLOWED_HOSTS", "Falta ALLOWED_HOSTS"),
        ("CSRF_TRUSTED_ORIGINS", "Falta CSRF_TRUSTED_ORIGINS"),
    ],
)
def test_sin_las_variables_obligatorias_no_arranca(variable, mensaje):
    resultado = cargar(**{variable: ""})
    assert resultado.returncode != 0
    assert mensaje in resultado.stderr


def test_un_samesite_invalido_no_arranca():
    resultado = cargar(JWT_REFRESH_COOKIE_SAMESITE="Abierta")
    assert resultado.returncode != 0
    assert "no es válido" in resultado.stderr


def test_check_deploy_no_marca_advertencias():
    resultado = subprocess.run(
        [sys.executable, "manage.py", "check", "--deploy", "--fail-level", "WARNING"],
        cwd=BACKEND,
        env=entorno(),
        capture_output=True,
        text=True,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stdout + resultado.stderr
    assert "no issues" in resultado.stdout


# --- Deploy en Render y Supabase (issue #99) ---------------------------------------------

SUPABASE = "postgresql://postgres.abcdefghij:clave@aws-0-us-east-1.pooler.supabase.com"


def test_la_base_exige_ssl(prod):
    assert prod["DATABASES"]["default"]["OPTIONS"]["sslmode"] == "require"


@pytest.mark.parametrize("pedido", ["disable", "allow", "prefer"])
def test_la_base_exige_ssl_aunque_la_url_pida_menos(pedido):
    resultado = cargar(DATABASE_URL=f"{SUPABASE}:5432/postgres?sslmode={pedido}")
    assert resultado.returncode == 0, resultado.stderr
    assert json.loads(resultado.stdout)["DATABASES"]["default"]["OPTIONS"]["sslmode"] == "require"


def test_la_base_respeta_un_ssl_mas_estricto():
    resultado = cargar(DATABASE_URL=f"{SUPABASE}:5432/postgres?sslmode=verify-full")
    assert resultado.returncode == 0, resultado.stderr
    opciones = json.loads(resultado.stdout)["DATABASES"]["default"]["OPTIONS"]
    assert opciones["sslmode"] == "verify-full"


def test_la_base_toma_la_cadena_del_session_pooler_de_supabase():
    resultado = cargar(DATABASE_URL=f"{SUPABASE}:5432/postgres")
    assert resultado.returncode == 0, resultado.stderr
    base = json.loads(resultado.stdout)["DATABASES"]["default"]
    assert base["HOST"] == "aws-0-us-east-1.pooler.supabase.com"
    assert base["USER"] == "postgres.abcdefghij"
    assert str(base["PORT"]) == "5432"
    assert base["CONN_MAX_AGE"] == 60
    assert base["CONN_HEALTH_CHECKS"] is True


def test_el_pooler_en_modo_transaccion_no_arranca():
    """El puerto 6543 no admite los prepared statements de psycopg: fallaría al rato,
    con la API ya publicada."""
    resultado = cargar(DATABASE_URL=f"{SUPABASE}:6543/postgres")
    assert resultado.returncode != 0
    assert "Session pooler" in resultado.stderr


def test_el_host_de_render_se_agrega_solo():
    resultado = cargar(ALLOWED_HOSTS="", RENDER_EXTERNAL_HOSTNAME="preventa-api.onrender.com")
    assert resultado.returncode == 0, resultado.stderr
    assert json.loads(resultado.stdout)["ALLOWED_HOSTS"] == ["preventa-api.onrender.com"]


def test_el_host_de_render_se_suma_a_los_de_allowed_hosts():
    resultado = cargar(RENDER_EXTERNAL_HOSTNAME="preventa-api.onrender.com")
    assert resultado.returncode == 0, resultado.stderr
    assert json.loads(resultado.stdout)["ALLOWED_HOSTS"] == [API, "preventa-api.onrender.com"]


def test_whitenoise_sirve_los_estaticos_despues_de_security_middleware(prod):
    middleware = prod["MIDDLEWARE"]
    seguridad = middleware.index("django.middleware.security.SecurityMiddleware")
    assert middleware[seguridad + 1] == "whitenoise.middleware.WhiteNoiseMiddleware"
    assert prod["STORAGES"]["staticfiles"]["BACKEND"] == (
        "whitenoise.storage.CompressedManifestStaticFilesStorage"
    )
