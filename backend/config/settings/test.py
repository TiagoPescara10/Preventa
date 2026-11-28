"""Settings que usa pytest (en local y en CI)."""

from .base import *  # noqa: F403

DEBUG = False
ALLOWED_HOSTS = ["testserver", "localhost"]

# Hashing rápido: los tests crean muchos usuarios.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

JWT_REFRESH_COOKIE["SECURE"] = False  # noqa: F405
