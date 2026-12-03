"""Settings de producción (API en Render, detrás del proxy de Vercel).

Arquitectura (docs/seguridad.md): el frontend (Vercel) reenvía /api/* a la API (Render),
así el navegador ve la API en el mismo origen que el frontend. Por eso la cookie del
refresh puede quedar en SameSite=Lax y no hace falta CORS. Login, refresh y logout
verifican además el header Origin (core/seguridad.py).

Todo lo que cambia entre despliegues sale de variables de entorno (ver docs/deploy.md).
`manage.py check --deploy` no marca advertencias (lo verifica el CI).
"""

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import (
    ALLOWED_HOSTS,
    CSRF_TRUSTED_ORIGINS,
    DATABASES,
    MIDDLEWARE,
    REST_FRAMEWORK,
    SIMPLE_JWT,
    env,
)
from .cookies import cookie_refresh

# Nunca DEBUG en producción, diga lo que diga el entorno: con DEBUG, Django muestra
# trazas, settings y SQL en las páginas de error.
DEBUG = False

# Render define RENDER_EXTERNAL_HOSTNAME (preventa-api.onrender.com) en cada servicio
# web. Es el Host de los pedidos que llegan por el proxy de Vercel y del health check, así
# que se agrega solo: ALLOWED_HOSTS queda para dominios propios o para correr fuera de
# Render.
_HOST_RENDER = env.str("RENDER_EXTERNAL_HOSTNAME", default="")
if _HOST_RENDER and _HOST_RENDER not in ALLOWED_HOSTS:
    ALLOWED_HOSTS = [*ALLOWED_HOSTS, _HOST_RENDER]

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "Falta ALLOWED_HOSTS: el dominio de la API (en Render se toma solo de "
        "RENDER_EXTERNAL_HOSTNAME)."
    )
if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured(
        "Falta CSRF_TRUSTED_ORIGINS: la URL del frontend en Vercel (https://...). Sin ella, "
        "el login, el refresh y el logout rechazan todos los pedidos del navegador."
    )

# --- Base de datos ---------------------------------------------------------
# Supabase, por el pooler en modo sesión (puerto 5432): la conexión directa es solo IPv6
# y Render sale por IPv4. El modo transacción (puerto 6543) no admite los prepared
# statements que usa psycopg, así que se rechaza al arrancar.
_BASE = DATABASES["default"]
if str(_BASE.get("PORT")) == "6543":
    raise ImproperlyConfigured(
        "DATABASE_URL usa el puerto 6543 (pooler de Supabase en modo transacción). Usá la "
        "cadena del Session pooler, con el puerto 5432 (ver docs/deploy.md)."
    )
# SSL obligatorio, aunque la URL diga otra cosa: los datos viajan entre Render y Supabase
# por internet. Si la URL pide algo más estricto (verify-ca o verify-full), se respeta.
_OPCIONES = _BASE.setdefault("OPTIONS", {})
if _OPCIONES.get("sslmode") not in ("require", "verify-ca", "verify-full"):
    _OPCIONES["sslmode"] = "require"
# Conexiones persistentes entre pedidos: abrir una con SSL contra el pooler tarda. Cada
# worker de gunicorn tiene una, y el pooler del plan gratis admite pocas (docs/deploy.md).
_BASE["CONN_MAX_AGE"] = env.int("CONN_MAX_AGE", default=60)
_BASE["CONN_HEALTH_CHECKS"] = True

# --- Archivos estáticos ----------------------------------------------------
# Los del admin de Django y de DRF. `collectstatic` (en build.sh) los copia a STATIC_ROOT
# comprimidos y con un hash en el nombre, y WhiteNoise los sirve desde gunicorn con cache
# largo: en Render no hay nginx. Va justo después de SecurityMiddleware, para que la
# redirección a https y los headers de seguridad también los cubran. En desarrollo los
# sirve runserver.
_SEGURIDAD = MIDDLEWARE.index("django.middleware.security.SecurityMiddleware")
MIDDLEWARE = [
    *MIDDLEWARE[: _SEGURIDAD + 1],
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[_SEGURIDAD + 1 :],
]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# --- HTTPS -----------------------------------------------------------------
# Render termina el TLS y le pasa la request a gunicorn por http con X-Forwarded-Proto.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
# El health check de Render puede llegar por http interno: no se redirige.
SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]
SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# Sin preload a propósito: la lista de preload es casi irreversible y se pide para el
# dominio raíz. La API vive en un subdominio de onrender.com (no es nuestro); con un
# dominio propio se puede evaluar. Por eso se silencia la advertencia security.W021.
SILENCED_SYSTEM_CHECKS = ["security.W021"]

# --- Cookies y headers -----------------------------------------------------
SESSION_COOKIE_SECURE = True  # sesión del admin de Django
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# La cookie del refresh siempre Secure; SameSite sale del entorno (Lax con el proxy de
# Vercel; None solo si algún día el front llama a la API entre sitios).
JWT_REFRESH_COOKIE = cookie_refresh(
    secure=True,
    samesite=env("JWT_REFRESH_COOKIE_SAMESITE"),
    max_age=int(SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
)

# --- API -------------------------------------------------------------------
REST_FRAMEWORK = {
    **REST_FRAMEWORK,
    # Solo JSON: sin la API navegable de DRF (formularios HTML) en producción.
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    # Proxies delante de gunicorn (Vercel y Render): el throttling por IP toma la IP del
    # cliente de X-Forwarded-For contando desde el final. Ver docs/seguridad.md.
    "NUM_PROXIES": env.int("NUM_PROXIES", default=2),
}

# Contadores del throttling compartidos entre workers de gunicorn. La tabla se crea con
# `python manage.py createcachetable` (en build.sh, ver docs/deploy.md).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "cache_django",
    }
}
