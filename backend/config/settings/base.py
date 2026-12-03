"""Settings base compartidos por todos los entornos (dev, test, prod)."""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, []),
    CORS_ALLOWED_ORIGINS=(list, []),
    CSRF_TRUSTED_ORIGINS=(list, []),
    # Lax: front y API en el mismo sitio (localhost, o el proxy de Vercel en producción).
    # None solo si la cookie tiene que viajar entre sitios distintos (exige Secure).
    JWT_REFRESH_COOKIE_SAMESITE=(str, "Lax"),
)
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env("DEBUG")
ALLOWED_HOSTS = env("ALLOWED_HOSTS")

# --- Aplicaciones ----------------------------------------------------------

DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",  # el logout invalida el refresh
    "drf_spectacular",
    "corsheaders",
]

LOCAL_APPS = [
    "apps.usuarios",
    "apps.clientes",
    "apps.catalogo",
    "apps.pedidos",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --- Base de datos ---------------------------------------------------------

DATABASES = {"default": env.db("DATABASE_URL")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Autenticación ---------------------------------------------------------

# Modelo de usuario propio: se tiene que configurar ANTES de la primera migración.
AUTH_USER_MODEL = "usuarios.Usuario"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- i18n / zona horaria ---------------------------------------------------

LANGUAGE_CODE = "es-ar"
TIME_ZONE = "America/Argentina/Cordoba"
USE_I18N = True
USE_TZ = True

# --- Archivos estáticos ----------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# --- Django REST Framework -------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.PaginacionEstandar",
    "PAGE_SIZE": 20,
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exceptions.exception_handler",
    # Límite de intentos de login (ver apps/usuarios/throttles.py): por IP, contra un
    # ataque desde una máquina, y por email, contra uno distribuido sobre una cuenta.
    "DEFAULT_THROTTLE_RATES": {
        "login_ip": "20/min",
        "login_email": "10/hour",
        # Chequeo de la base (core/throttles.py): UptimeRobot lo llama cada 5 minutos.
        "health_db_ip": "6/min",
        "health_db_total": "30/min",
    },
}

# El throttling guarda los contadores en el cache. En memoria alcanza para desarrollo y
# tests; producción usa la base para que todos los workers compartan los contadores.
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# --- JWT (simplejwt) -------------------------------------------------------
# Access token: se devuelve en el body de la respuesta; el frontend lo guarda en memoria.
# Refresh token: se envía solo como cookie httpOnly.

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# La cookie del refresh (JWT_REFRESH_COOKIE) la define cada entorno con cookies.py:
# Secure depende del entorno (http en local, https en producción) y SameSite sale de
# JWT_REFRESH_COOKIE_SAMESITE. Se valida al arrancar: SameSite=None exige Secure.

# --- CORS ------------------------------------------------------------------

CORS_ALLOWED_ORIGINS = env("CORS_ALLOWED_ORIGINS")
CORS_ALLOW_CREDENTIALS = True  # necesario para la cookie del refresh
# Orígenes desde los que se aceptan login, refresh y logout (core/seguridad.py), además
# del panel de administración de Django. En producción, la URL del frontend en Vercel.
CSRF_TRUSTED_ORIGINS = env("CSRF_TRUSTED_ORIGINS")

# --- OpenAPI (drf-spectacular) ---------------------------------------------

# Swagger UI en /api/docs/ y Redoc en /api/redoc/. La descripción general (autenticación,
# errores, paginación) está en config/api.md. Los resúmenes, descripciones y ejemplos de
# cada endpoint, en el esquema.py de cada app; las piezas compartidas, en core/esquema.py.

SPECTACULAR_SETTINGS = {
    "TITLE": "Preventa API",
    "DESCRIPTION": (BASE_DIR / "config" / "api.md").read_text(encoding="utf-8"),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Estado del pedido y estados del historial usan las mismas opciones: un solo enum.
    "ENUM_NAME_OVERRIDES": {"EstadoPedidoEnum": "apps.pedidos.models.EstadoPedido"},
    # Secciones de Swagger, en este orden (los nombres están en core/esquema.py).
    "TAGS": [
        {
            "name": "Autenticación",
            "description": "Login, renovación del access token, logout y usuario actual.",
        },
        {
            "name": "Usuarios",
            "description": "Alta y gestión de usuarios de los tres roles. Solo ADMIN.",
        },
        {
            "name": "Zonas",
            "description": "Zonas de reparto: días, hora de corte y pedido mínimo (RN-01, RN-02).",
        },
        {
            "name": "Clientes",
            "description": "Comercios que compran: zona, lista de precios y datos fiscales.",
        },
        {
            "name": "Catálogo",
            "description": (
                "Categorías y productos (ABM y stock), y el catálogo con precios para armar "
                "pedidos (HU-08)."
            ),
        },
        {
            "name": "Listas de precios",
            "description": "Listas de precios y el precio de cada producto en cada lista (RN-05).",
        },
        {
            "name": "Pedidos",
            "description": "Alta, consulta, modificación, cancelación y cambio de estado.",
        },
        {
            "name": "Panel",
            "description": "Panel del día y consolidado de armado (HU-15 y HU-16).",
        },
        {"name": "Sistema", "description": "Endpoints técnicos (chequeo de vida)."},
    ],
    # 401, 403 y 404 comunes a todas las operaciones (core/esquema.py). El primero es el
    # hook por defecto de spectacular, que hay que repetir al definir la lista.
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "core.esquema.agregar_errores_comunes",
    ],
    "SWAGGER_UI_SETTINGS": {
        # El token pegado en "Authorize" sobrevive a recargar la página.
        "persistAuthorization": True,
        "docExpansion": "none",
        "filter": True,
        "displayRequestDuration": True,
    },
    # Redoc 2: el `redoc@latest` que trae drf-spectacular ya es Redoc 3, que no funciona
    # con su plantilla (la página queda en blanco).
    "REDOC_DIST": "https://cdn.jsdelivr.net/npm/redoc@2.5.1",
}

# --- Logs ------------------------------------------------------------------
# Con DEBUG=False, Django manda los errores 500 por mail a ADMINS (no hay) y no los
# muestra: acá van a la consola, que es lo que guarda Render. La respuesta al cliente
# nunca lleva la traza (ver core/views.py).

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"consola": {"class": "logging.StreamHandler"}},
    "loggers": {
        "django.request": {"handlers": ["consola"], "level": "ERROR", "propagate": False},
        "django.security": {"handlers": ["consola"], "level": "WARNING", "propagate": False},
        # Errores de la propia API, por ejemplo el chequeo de la base que falla.
        "core": {"handlers": ["consola"], "level": "WARNING", "propagate": False},
    },
}
