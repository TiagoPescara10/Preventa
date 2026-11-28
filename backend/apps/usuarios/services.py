"""Reglas de negocio de usuarios (gestión de usuarios y roles).

Las reglas lanzan core.exceptions.ReglaDeNegocioError. El formato de la entrada (incluida
la fortaleza de la contraseña) lo validan los serializers antes de llegar a estas funciones.
"""

from django.db import transaction

from core.exceptions import ConflictoError

from .models import Rol, Usuario

# RN-15: un administrador no puede desactivarse a sí mismo ni quitarse el rol ADMIN.
CODIGO_PROTECCION_ADMIN = "RN-15"


def _preparar_vinculo_cliente(usuario: Usuario) -> None:
    """Punto de extensión para el vínculo rol CLIENTE -> Cliente.

    TODO(HU-05): cuando exista el modelo Cliente (Sprint 2), un usuario con
    rol CLIENTE debe tener un cliente: exigirlo acá y rechazar (400) si no lo tiene.
    """


@transaction.atomic
def crear_usuario(*, email: str, nombre: str, rol: str, password: str) -> Usuario:
    usuario = Usuario.objects.create_user(email=email, password=password, nombre=nombre, rol=rol)
    _preparar_vinculo_cliente(usuario)
    return usuario


@transaction.atomic
def editar_usuario(
    *, usuario: Usuario, actor: Usuario, nombre: str | None = None, rol: str | None = None
) -> Usuario:
    """Edita nombre y/o rol. El email no se puede editar.

    Un administrador no puede quitarse su propio rol ADMIN (RN-15).
    """
    if rol is not None and usuario.pk == actor.pk and usuario.rol == Rol.ADMIN and rol != Rol.ADMIN:
        raise ConflictoError(CODIGO_PROTECCION_ADMIN, "No podés quitarte el rol de Administrador.")

    campos = []
    if nombre is not None:
        usuario.nombre = nombre
        campos.append("nombre")
    if rol is not None:
        usuario.rol = rol
        campos.append("rol")
    if campos:
        usuario.save(update_fields=[*campos, "actualizado_en"])
        _preparar_vinculo_cliente(usuario)
    return usuario


@transaction.atomic
def desactivar_usuario(*, usuario: Usuario, actor: Usuario) -> Usuario:
    """Baja lógica (RN-09). Idempotente. El usuario ya no puede iniciar sesión ni refrescar.

    Un administrador no puede desactivarse a sí mismo (RN-15).
    """
    if usuario.pk == actor.pk:
        raise ConflictoError(CODIGO_PROTECCION_ADMIN, "No podés desactivar tu propio usuario.")
    if usuario.is_active:
        usuario.is_active = False
        usuario.save(update_fields=["is_active", "actualizado_en"])
    return usuario


@transaction.atomic
def activar_usuario(*, usuario: Usuario) -> Usuario:
    """Deshace la baja lógica. Idempotente."""
    if not usuario.is_active:
        usuario.is_active = True
        usuario.save(update_fields=["is_active", "actualizado_en"])
    return usuario
