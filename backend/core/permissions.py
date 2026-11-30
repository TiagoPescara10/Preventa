"""Permisos de DRF por rol. El backend es la fuente de verdad del acceso."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class _TieneRol(BasePermission):
    rol: str = ""

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            # Django considera autenticados a los usuarios inactivos; se los rechaza
            # también acá en vez de depender solo del backend de autenticación.
            and user.is_active
            and getattr(user, "rol", None) == self.rol
        )


class IsAdmin(_TieneRol):
    rol = "ADMIN"


class IsOperador(_TieneRol):
    rol = "OPERADOR"


class IsCliente(_TieneRol):
    rol = "CLIENTE"


class SoloLectura(BasePermission):
    """Solo métodos de lectura (GET, HEAD, OPTIONS).

    Se combina con un rol, por ejemplo `IsAdmin | (IsOperador & SoloLectura)`:
    el Operador puede ver pero no modificar.
    """

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS
