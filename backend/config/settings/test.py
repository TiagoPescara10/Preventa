"""Settings que usa pytest (en local y en CI)."""

from .base import *  # noqa: F403
from .cookies import cookie_refresh

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]

# Hashing rápido: los tests crean muchos usuarios.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# Los tests no dependen del .env local: cookie Lax sin Secure (el cliente de pruebas es
# http) y el frontend de desarrollo como único origen confiable.
JWT_REFRESH_COOKIE = cookie_refresh(
    secure=False,
    samesite="Lax",
    max_age=int(SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),  # noqa: F405
)
CSRF_TRUSTED_ORIGINS = ["http://localhost:5173"]
CORS_ALLOWED_ORIGINS = ["http://localhost:5173"]
