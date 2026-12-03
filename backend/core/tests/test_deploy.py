"""Archivos del deploy (issue #99): render.yaml, build.sh y gunicorn.conf.py.

Un error en ellos no lo detecta ningún otro test, y en Render aparece recién al
desplegar. También verifica que no haya secretos en el repo.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from django.urls import reverse

BACKEND = Path(__file__).resolve().parents[2]
RAIZ = BACKEND.parent


@pytest.fixture(scope="module")
def servicio():
    blueprint = yaml.safe_load((RAIZ / "render.yaml").read_text(encoding="utf-8"))
    (web,) = blueprint["services"]
    return web


@pytest.fixture(scope="module")
def variables(servicio):
    return {v["key"]: v for v in servicio["envVars"]}


# --- render.yaml --------------------------------------------------------------------------


def test_servicio_web_gratis_desde_backend(servicio):
    assert servicio["type"] == "web"
    assert servicio["runtime"] == "python"
    assert servicio["plan"] == "free"
    assert servicio["rootDir"] == "backend"
    assert servicio["buildCommand"] == "bash build.sh"
    assert servicio["startCommand"] == "gunicorn config.wsgi"


def test_el_health_check_es_el_liviano_y_no_el_de_la_base(servicio):
    assert servicio["healthCheckPath"] == reverse("health")


def test_arranca_con_los_settings_de_produccion(variables):
    assert variables["DJANGO_SETTINGS_MODULE"]["value"] == "config.settings.prod"


def test_la_version_de_python_es_la_del_ci(variables):
    """Render exige la versión completa (x.y.z) en PYTHON_VERSION."""
    version = variables["PYTHON_VERSION"]["value"]
    assert re.fullmatch(r"3\.12\.\d+", version)
    ci = (RAIZ / ".github" / "workflows" / "backend.yml").read_text(encoding="utf-8")
    assert 'python-version: "3.12"' in ci


def test_los_secretos_no_tienen_valor_en_el_blueprint(variables):
    """SECRET_KEY, la URL de la base y el origen del frontend se cargan en el dashboard
    (sync: false)."""
    assert variables["SECRET_KEY"] == {"key": "SECRET_KEY", "sync": False}
    assert variables["DATABASE_URL"] == {"key": "DATABASE_URL", "sync": False}
    assert variables["CSRF_TRUSTED_ORIGINS"] == {"key": "CSRF_TRUSTED_ORIGINS", "sync": False}
    assert "DEMO_PASSWORD" not in variables  # seed_demo se corre a mano (docs/deploy.md)


def test_la_secret_key_no_la_genera_render(variables):
    """generateValue da una clave más corta que los 50 caracteres que exige
    check --deploy (security.W009): el build de Render falla."""
    assert "generateValue" not in variables["SECRET_KEY"]


def test_ninguna_variable_con_valor_es_un_secreto(variables):
    con_valor = {k: v["value"] for k, v in variables.items() if "value" in v}
    assert set(con_valor) == {
        "PYTHON_VERSION",
        "DJANGO_SETTINGS_MODULE",
        "CORS_ALLOWED_ORIGINS",
        "NUM_PROXIES",
        "JWT_REFRESH_COOKIE_SAMESITE",
        "WEB_CONCURRENCY",
    }
    for valor in con_valor.values():
        assert "://" not in valor and "@" not in valor


def test_sin_cors_y_con_los_dos_proxies(variables):
    assert variables["CORS_ALLOWED_ORIGINS"]["value"] == ""
    assert variables["NUM_PROXIES"]["value"] == "2"
    assert variables["JWT_REFRESH_COOKIE_SAMESITE"]["value"] == "Lax"


# --- build.sh -----------------------------------------------------------------------------


def test_el_build_corta_en_el_primer_error():
    script = (BACKEND / "build.sh").read_text(encoding="utf-8")
    assert "set -o errexit" in script


def test_el_build_instala_junta_estaticos_migra_y_crea_el_cache_en_orden():
    script = (BACKEND / "build.sh").read_text(encoding="utf-8")
    pasos = [
        "pip install --requirement requirements/base.txt",
        "python manage.py collectstatic --noinput",
        "python manage.py migrate --noinput",
        "python manage.py createcachetable",
        "python manage.py check --deploy --fail-level WARNING",
    ]
    posiciones = [script.index(paso) for paso in pasos]
    assert posiciones == sorted(posiciones)


@pytest.mark.skipif(shutil.which("bash") is None, reason="sin bash")
def test_el_build_es_un_script_de_bash_valido():
    resultado = subprocess.run(
        ["bash", "-n", "build.sh"], cwd=BACKEND, capture_output=True, text=True, check=False
    )
    assert resultado.returncode == 0, resultado.stderr


# --- gunicorn.conf.py ---------------------------------------------------------------------


def _gunicorn(monkeypatch, **entorno) -> dict:
    for clave in ("PORT", "WEB_CONCURRENCY"):
        monkeypatch.delenv(clave, raising=False)
    for clave, valor in entorno.items():
        monkeypatch.setenv(clave, valor)
    # gunicorn ejecuta el archivo y toma sus variables: acá se hace lo mismo.
    config: dict = {}
    exec((BACKEND / "gunicorn.conf.py").read_text(encoding="utf-8"), config)
    return config


def test_gunicorn_escucha_en_el_puerto_que_da_render(monkeypatch):
    config = _gunicorn(monkeypatch, PORT="10000", WEB_CONCURRENCY="3")
    assert config["bind"] == "0.0.0.0:10000"
    assert config["workers"] == 3


def test_gunicorn_tiene_valores_por_defecto(monkeypatch):
    config = _gunicorn(monkeypatch)
    assert config["bind"] == "0.0.0.0:8000"
    assert config["workers"] == 2


def test_gunicorn_loguea_x_forwarded_for_para_verificar_num_proxies(monkeypatch):
    config = _gunicorn(monkeypatch)
    assert config["accesslog"] == "-"
    assert "{x-forwarded-for}i" in config["access_log_format"]
    # Nunca headers con credenciales.
    assert "authorization" not in config["access_log_format"].lower()
    assert "cookie" not in config["access_log_format"].lower()


# --- Sin secretos en el repo --------------------------------------------------------------

PERMITIDOS = {"backend/.env.example", "frontend/.env.example", "frontend/.env.production"}


@pytest.mark.skipif(shutil.which("git") is None, reason="sin git")
def test_no_hay_archivos_de_entorno_en_el_repo():
    resultado = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        check=False,
    )
    if resultado.returncode != 0:
        pytest.skip("no es un repositorio de git")
    archivos = resultado.stdout.splitlines()
    de_entorno = {a for a in archivos if re.search(r"(^|/)\.env(\.|$)", a)}
    assert de_entorno <= PERMITIDOS
