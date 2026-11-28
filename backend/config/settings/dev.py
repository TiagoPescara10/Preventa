"""Settings de desarrollo local."""

from .base import *  # noqa: F403

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# El desarrollo local corre sobre http, así que la cookie del refresh no puede ser Secure.
JWT_REFRESH_COOKIE["SECURE"] = False  # noqa: F405
