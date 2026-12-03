"""Defensa contra CSRF de los endpoints que usan la cookie del refresh (login, refresh y
logout).

El resto de la API se autentica con el header Authorization (Bearer), que un sitio ajeno
no puede agregar: no es atacable por CSRF. Estos tres endpoints, en cambio, actúan con una
cookie que el navegador manda sola. SameSite=Lax ya la frena en los POST desde otros
sitios; esto es la segunda capa (y la única si algún día la cookie pasa a SameSite=None).

Se verifica el origen con los headers estándar (recomendación de OWASP):

- Si viene `Origin`, tiene que ser el de la propia API o uno de CSRF_TRUSTED_ORIGINS. Los
  navegadores lo mandan en todo POST hecho con fetch/XHR o con un formulario.
- Si no viene `Origin` pero sí `Referer`, se usa el origen del Referer.
- `Origin: null` (iframes sandbox, redirecciones raras) se rechaza.
- Si no viene ninguno, se acepta: no es un navegador (curl, tests, scripts), y sin
  navegador no hay CSRF (el atacante necesita que el navegador de la víctima mande la
  cookie).
"""

from urllib.parse import urlsplit

from django.conf import settings
from rest_framework.permissions import BasePermission

MENSAJE_ORIGEN = "Origen no permitido: este pedido tiene que venir desde la aplicación."


def _origen_de_url(url: str) -> str | None:
    partes = urlsplit(url)
    if not partes.scheme or not partes.netloc:
        return None
    return f"{partes.scheme}://{partes.netloc}".lower()


def origen_del_pedido(request) -> str | None:
    """El origen que declara el navegador: Origin o, si no está, el del Referer. None si no
    viene ninguno. Devuelve "null" tal cual (se rechaza)."""
    origen = request.headers.get("Origin")
    if origen is not None:
        return origen.strip().lower()
    referer = request.headers.get("Referer")
    if referer:
        return _origen_de_url(referer) or "null"
    return None


def origen_confiable(request) -> bool:
    origen = origen_del_pedido(request)
    if origen is None:
        return True
    propio = f"{request.scheme}://{request.get_host()}".lower()
    permitidos = {o.strip().rstrip("/").lower() for o in settings.CSRF_TRUSTED_ORIGINS}
    return origen == propio or origen in permitidos


class OrigenConfiable(BasePermission):
    """Permiso de DRF para login, refresh y logout: 403 si el pedido viene de otro sitio.

    No exige estar autenticado (esos endpoints son públicos).
    """

    message = MENSAJE_ORIGEN

    def has_permission(self, request, view):
        return origen_confiable(request)
