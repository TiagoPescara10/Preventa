"""Reglas de negocio (RN-xx) de clientes, aplicadas dentro de transacciones.

Las reglas lanzan core.exceptions.ReglaDeNegocioError (400) o ConflictoError (409).
Es la capa más testeada (tests/test_services.py).
"""

from datetime import time
from decimal import Decimal

from django.db import transaction

from apps.catalogo.models import ListaPrecios
from apps.catalogo.services import error_lista_asignable
from core.exceptions import ConflictoError, ReglaDeNegocioError

from . import selectors
from .models import Cliente, Zona

CODIGO_BAJA_LOGICA = "RN-09"


def normalizar_dias(dias: list[int]) -> list[int]:
    """Días de reparto ordenados (lunes primero) y sin repetidos.

    El formato (al menos un día, sin repetidos, de lunes a sábado) lo validan los
    serializers con un 400 por campo, y la base lo exige con CHECK constraints.
    """
    return sorted(set(dias))


@transaction.atomic
def crear_zona(
    *, nombre: str, dias_reparto: list[int], hora_corte: time, monto_minimo: Decimal
) -> Zona:
    return Zona.objects.create(
        nombre=nombre.strip(),
        dias_reparto=normalizar_dias(dias_reparto),
        hora_corte=hora_corte,
        monto_minimo=monto_minimo,
    )


@transaction.atomic
def editar_zona(
    *,
    zona: Zona,
    nombre: str | None = None,
    dias_reparto: list[int] | None = None,
    hora_corte: time | None = None,
    monto_minimo: Decimal | None = None,
) -> Zona:
    """Edición parcial: solo cambia los campos recibidos."""
    cambios = {
        "nombre": nombre.strip() if nombre is not None else None,
        "dias_reparto": normalizar_dias(dias_reparto) if dias_reparto is not None else None,
        "hora_corte": hora_corte,
        "monto_minimo": monto_minimo,
    }
    campos = [campo for campo, valor in cambios.items() if valor is not None]
    for campo in campos:
        setattr(zona, campo, cambios[campo])
    if campos:
        zona.save(update_fields=[*campos, "actualizado_en"])
    return zona


@transaction.atomic
def desactivar_zona(*, zona: Zona) -> Zona:
    """Baja lógica (RN-09). Idempotente.

    No se puede desactivar una zona que tenga clientes activos (409).
    """
    if not zona.activo:
        return zona
    clientes_activos = selectors.contar_clientes_activos(zona)
    if clientes_activos:
        raise ConflictoError(
            CODIGO_BAJA_LOGICA,
            f"No se puede desactivar la zona {zona.nombre}: tiene {clientes_activos} "
            "cliente(s) activo(s). Pasalos a otra zona o desactivalos primero.",
        )
    zona.desactivar()
    return zona


@transaction.atomic
def activar_zona(*, zona: Zona) -> Zona:
    """Deshace la baja lógica. Idempotente."""
    if not zona.activo:
        zona.activar()
    return zona


# --- clientes -------------------------------------------------------------------

CLIENTE_EDITABLES = (
    "razon_social",
    "nombre_fantasia",
    "cuit",
    "direccion",
    "localidad",
    "telefono",
)


def error_zona_asignable(zona: Zona) -> str | None:
    """RN-09: una zona inactiva no se puede asignar a un cliente. Mensaje de error o None."""
    if not zona.activo:
        return f"La zona {zona.nombre} está inactiva: elegí una zona activa."
    return None


def _validar_zona_asignable(zona: Zona) -> None:
    error = error_zona_asignable(zona)
    if error:
        raise ReglaDeNegocioError(CODIGO_BAJA_LOGICA, error)


def _validar_lista_asignable(lista: ListaPrecios) -> None:
    error = error_lista_asignable(lista)
    if error:
        raise ReglaDeNegocioError(CODIGO_BAJA_LOGICA, error)


@transaction.atomic
def crear_cliente(
    *,
    razon_social: str,
    nombre_fantasia: str,
    cuit: str,
    direccion: str,
    localidad: str,
    telefono: str,
    zona: Zona,
    lista_precios: ListaPrecios,
) -> Cliente:
    """Alta de un comercio. El CUIT llega validado y normalizado por el serializer.

    La zona y la lista de precios tienen que estar activas (RN-09).
    """
    _validar_zona_asignable(zona)
    _validar_lista_asignable(lista_precios)
    return Cliente.objects.create(
        razon_social=razon_social,
        nombre_fantasia=nombre_fantasia,
        cuit=cuit,
        direccion=direccion,
        localidad=localidad,
        telefono=telefono,
        zona=zona,
        lista_precios=lista_precios,
    )


@transaction.atomic
def editar_cliente(
    *,
    cliente: Cliente,
    zona: Zona | None = None,
    lista_precios: ListaPrecios | None = None,
    **datos,
) -> Cliente:
    """Edición parcial. Cambiar a una zona o lista de precios inactiva da 400 (RN-09).

    Si el cliente ya tiene una zona o lista inactiva (solo pasa si está inactivo), se
    pueden editar los demás datos sin cambiarla.
    """
    campos = [campo for campo in CLIENTE_EDITABLES if datos.get(campo) is not None]
    for campo in campos:
        setattr(cliente, campo, datos[campo])
    if zona is not None and zona.pk != cliente.zona_id:
        _validar_zona_asignable(zona)
        cliente.zona = zona
        campos.append("zona")
    if lista_precios is not None and lista_precios.pk != cliente.lista_precios_id:
        _validar_lista_asignable(lista_precios)
        cliente.lista_precios = lista_precios
        campos.append("lista_precios")
    if campos:
        cliente.save(update_fields=[*campos, "actualizado_en"])
    return cliente


@transaction.atomic
def desactivar_cliente(*, cliente: Cliente) -> Cliente:
    """Baja lógica (RN-09). Idempotente. Un cliente inactivo no puede crear pedidos."""
    if cliente.activo:
        cliente.desactivar()
    return cliente


@transaction.atomic
def activar_cliente(*, cliente: Cliente) -> Cliente:
    """Deshace la baja lógica. Idempotente.

    Si su zona o su lista de precios está inactiva da 409 (RN-09): ninguna de las dos
    puede tener clientes activos.
    """
    if cliente.activo:
        return cliente
    if not cliente.zona.activo:
        raise ConflictoError(
            CODIGO_BAJA_LOGICA,
            f"No se puede activar {cliente.nombre_fantasia}: su zona {cliente.zona.nombre} "
            "está inactiva. Activá la zona o pasá el cliente a otra zona primero.",
        )
    if not cliente.lista_precios.activo:
        raise ConflictoError(
            CODIGO_BAJA_LOGICA,
            f"No se puede activar {cliente.nombre_fantasia}: su lista de precios "
            f"{cliente.lista_precios.nombre} está inactiva. Activá la lista o asignale otra "
            "primero.",
        )
    cliente.activar()
    return cliente
