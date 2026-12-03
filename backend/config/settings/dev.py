"""Settings de desarrollo local."""

from .base import *  # noqa: F403
from .base import SIMPLE_JWT, env
from .cookies import cookie_refresh

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# El desarrollo local corre sobre http, así que la cookie del refresh no puede ser Secure.
JWT_REFRESH_COOKIE = cookie_refresh(
    secure=False,
    samesite=env("JWT_REFRESH_COOKIE_SAMESITE"),
    max_age=int(SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
)
