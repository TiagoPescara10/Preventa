"""Consultas de lectura reutilizables para usuarios (filtros por rol, usuarios activos, ...)."""

from django.db.models import Q, QuerySet

from .models import Usuario


def listar_usuarios(
    *, busqueda: str | None = None, rol: str | None = None, activo: bool | None = None
) -> QuerySet[Usuario]:
    """Usuarios ordenados por email.

    `busqueda` busca en email o nombre (sin distinguir mayúsculas).
    """
    usuarios = Usuario.objects.select_related("cliente__zona")
    if busqueda:
        usuarios = usuarios.filter(Q(email__icontains=busqueda) | Q(nombre__icontains=busqueda))
    if rol:
        usuarios = usuarios.filter(rol=rol)
    if activo is not None:
        usuarios = usuarios.filter(is_active=activo)
    return usuarios
