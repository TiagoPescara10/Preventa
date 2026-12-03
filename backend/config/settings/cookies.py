"""Configuración de la cookie del refresh token, validada al cargar los settings.

Vive aparte (sin dependencias de Django más allá de la excepción) para poder probarla sin
recargar los settings.
"""

from django.core.exceptions import ImproperlyConfigured

SAMESITE_VALIDOS = ("Lax", "Strict", "None")


def cookie_refresh(*, secure: bool, samesite: str, max_age: int) -> dict:
    """Los atributos de la cookie del refresh.

    - `samesite` acepta Lax, Strict o None (sin distinguir mayúsculas).
    - SameSite=None exige Secure: los navegadores descartan una cookie SameSite=None que
      no es Secure, y sin SameSite la cookie viajaría a cualquier sitio. Mejor fallar al
      arrancar que tener un login que "no anda" en producción.
    """
    normalizado = next((v for v in SAMESITE_VALIDOS if v.lower() == samesite.strip().lower()), None)
    if normalizado is None:
        raise ImproperlyConfigured(
            f"JWT_REFRESH_COOKIE_SAMESITE='{samesite}' no es válido: usá "
            f"{', '.join(SAMESITE_VALIDOS)}."
        )
    if normalizado == "None" and not secure:
        raise ImproperlyConfigured(
            "La cookie del refresh con SameSite=None tiene que ser Secure, y eso solo se "
            "puede con https: los navegadores la descartan si no. En local (http) usá Lax."
        )
    return {
        "NAME": "refresh_token",
        "PATH": "/api/v1/auth/",
        "HTTPONLY": True,
        "SECURE": secure,
        "SAMESITE": normalizado,
        "MAX_AGE": max_age,
    }
