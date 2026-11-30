"""Reglas de negocio de usuarios (gestión de usuarios y roles).

Las reglas lanzan core.exceptions.ReglaDeNegocioError. El formato de la entrada (incluida
la fortaleza de la contraseña) lo validan los serializers antes de llegar a estas funciones.
"""

from django.db import transaction

from apps.clientes.models import Cliente
from core.exceptions import ConflictoError, ReglaDeNegocioError

from .models import Rol, Usuario

# RN-15: un administrador no puede desactivarse a sí mismo ni quitarse el rol ADMIN.
CODIGO_PROTECCION_ADMIN = "RN-15"


CODIGO_VINCULO_CLIENTE = "VINCULO_CLIENTE"
CODIGO_BAJA_LOGICA = "RN-09"

# Valor por defecto de editar_usuario: "no tocar el cliente" (None significa desvincular).
NO_CAMBIA = object()


def error_vinculo_cliente(rol: str, cliente_id: int | None) -> str | None:
    """Regla del vínculo Usuario -> Cliente. Devuelve el mensaje de error o None si está bien.

    Un usuario CLIENTE tiene que tener un comercio; un ADMIN u OPERADOR no puede tenerlo.
    La usan este módulo, el serializer (error por campo) y Usuario.clean() (admin).
    """
    if rol == Rol.CLIENTE and cliente_id is None:
        return "Un usuario de rol Cliente tiene que estar vinculado a un comercio."
    if rol != Rol.CLIENTE and cliente_id is not None:
        return "Solo los usuarios de rol Cliente se vinculan a un comercio."
    return None


def error_comercio_asignable(cliente: Cliente) -> str | None:
    """RN-09: un usuario no se puede vincular a un comercio inactivo. Mensaje de error o None.

    Solo se controla al vincular o cambiar de comercio: si el comercio se desactiva
    después, sus usuarios siguen vinculados.
    """
    if not cliente.activo:
        return f"El comercio {cliente.nombre_fantasia} está inactivo: elegí un comercio activo."
    return None


def _validar_vinculo_cliente(usuario: Usuario) -> None:
    error = error_vinculo_cliente(usuario.rol, usuario.cliente_id)
    if error:
        raise ReglaDeNegocioError(CODIGO_VINCULO_CLIENTE, error)


def _validar_comercio_asignable(cliente: Cliente | None) -> None:
    error = error_comercio_asignable(cliente) if cliente is not None else None
    if error:
        raise ReglaDeNegocioError(CODIGO_BAJA_LOGICA, error)


@transaction.atomic
def crear_usuario(
    *, email: str, nombre: str, rol: str, password: str, cliente: Cliente | None = None
) -> Usuario:
    """Crea el usuario. Si es CLIENTE, `cliente` es obligatorio y activo; si no, no se admite."""
    _validar_vinculo_cliente(Usuario(rol=rol, cliente=cliente))
    _validar_comercio_asignable(cliente)
    return Usuario.objects.create_user(
        email=email, password=password, nombre=nombre, rol=rol, cliente=cliente
    )


@transaction.atomic
def editar_usuario(
    *,
    usuario: Usuario,
    actor: Usuario,
    nombre: str | None = None,
    rol: str | None = None,
    cliente=NO_CAMBIA,
) -> Usuario:
    """Edita nombre, rol y/o comercio. El email no se puede editar.

    - Un administrador no puede quitarse su propio rol ADMIN (RN-15).
    - Al pasar de CLIENTE a ADMIN u OPERADOR sin mandar `cliente`, se desvincula solo.
    - El resultado tiene que cumplir el vínculo con el comercio (400 si no).
    - No se puede pasar a un comercio inactivo (400, RN-09).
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
        if rol != Rol.CLIENTE and cliente is NO_CAMBIA and usuario.cliente_id is not None:
            cliente = None
    if cliente is not NO_CAMBIA:
        if cliente is not None and cliente.pk != usuario.cliente_id:
            _validar_comercio_asignable(cliente)
        usuario.cliente = cliente
        campos.append("cliente")
    if campos:
        _validar_vinculo_cliente(usuario)
        usuario.save(update_fields=[*campos, "actualizado_en"])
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
