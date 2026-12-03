"""Límite de intentos de login (throttling de DRF). Las tasas están en
settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].

- Por IP (`login_ip`): frena a una máquina que prueba contraseñas contra muchas cuentas.
- Por email (`login_email`): frena a un ataque contra una cuenta repartido entre muchas IP.
  También es el respaldo si la IP del cliente no es confiable (ver NUM_PROXIES en
  docs/seguridad.md).

Cuentan todos los intentos, buenos y malos: un usuario real no inicia sesión diez veces
por hora.
"""

import math

from rest_framework.exceptions import Throttled
from rest_framework.throttling import SimpleRateThrottle

from .models import UsuarioManager


class LoginPorIP(SimpleRateThrottle):
    scope = "login_ip"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginPorEmail(SimpleRateThrottle):
    scope = "login_email"

    def get_cache_key(self, request, view):
        email = request.data.get("email") if hasattr(request.data, "get") else None
        if not isinstance(email, str) or not email.strip():
            return None  # Sin email no hay login posible: lo rechaza la validación.
        # El mismo email que usa el login: sin espacios y en minúsculas (#105).
        ident = UsuarioManager.normalize_email(email)
        return self.cache_format % {"scope": self.scope, "ident": ident}


def _espera(segundos: float) -> str:
    if segundos < 60:
        n = max(1, math.ceil(segundos))
        return f"{n} segundo" if n == 1 else f"{n} segundos"
    n = math.ceil(segundos / 60)
    return f"{n} minuto" if n == 1 else f"{n} minutos"


class DemasiadosIntentos(Throttled):
    """429 con un mensaje en castellano y el header Retry-After (lo agrega DRF)."""

    def __init__(self, wait: float | None):
        espera = f" Probá de nuevo en {_espera(wait)}." if wait else " Probá de nuevo más tarde."
        super().__init__(detail=f"Demasiados intentos de inicio de sesión.{espera}")
        self.wait = math.ceil(wait) if wait else None
