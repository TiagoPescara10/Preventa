"""Reglas de negocio (RN-xx) de catalogo, aplicadas dentro de transacciones.

Las reglas lanzan core.exceptions.ReglaDeNegocioError (400) o ConflictoError (409).
Es la capa más testeada (tests/test_services.py).
"""

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.usuarios.models import Rol
from core.exceptions import AccesoDenegadoError, ConflictoError, ReglaDeNegocioError

from . import selectors
from .models import Categoria, ListaPrecios, Precio, Producto

CODIGO_BAJA_LOGICA = "RN-09"


# --- categorías -----------------------------------------------------------------


@transaction.atomic
def crear_categoria(*, nombre: str) -> Categoria:
    return Categoria.objects.create(nombre=nombre.strip())


@transaction.atomic
def editar_categoria(*, categoria: Categoria, nombre: str | None = None) -> Categoria:
    """Edición parcial: solo cambia los campos recibidos."""
    if nombre is not None:
        categoria.nombre = nombre.strip()
        categoria.save(update_fields=["nombre", "actualizado_en"])
    return categoria


@transaction.atomic
def desactivar_categoria(*, categoria: Categoria) -> Categoria:
    """Baja lógica (RN-09). Idempotente.

    No se puede desactivar una categoría que tenga productos activos (409).
    """
    if not categoria.activo:
        return categoria
    productos_activos = selectors.contar_productos_activos(categoria)
    if productos_activos:
        raise ConflictoError(
            CODIGO_BAJA_LOGICA,
            f"No se puede desactivar la categoría {categoria.nombre}: tiene "
            f"{productos_activos} producto(s) activo(s). Pasalos a otra categoría o "
            "desactivalos primero.",
        )
    categoria.desactivar()
    return categoria


@transaction.atomic
def activar_categoria(*, categoria: Categoria) -> Categoria:
    """Deshace la baja lógica. Idempotente."""
    if not categoria.activo:
        categoria.activar()
    return categoria


# --- productos ------------------------------------------------------------------

PRODUCTO_EDITABLES = ("codigo", "nombre", "presentacion")


def error_categoria_asignable(categoria: Categoria) -> str | None:
    """RN-09: una categoría inactiva no se asigna a un producto. Mensaje de error o None."""
    if not categoria.activo:
        return f"La categoría {categoria.nombre} está inactiva: elegí una categoría activa."
    return None


def _validar_categoria_asignable(categoria: Categoria) -> None:
    error = error_categoria_asignable(categoria)
    if error:
        raise ReglaDeNegocioError(CODIGO_BAJA_LOGICA, error)


@transaction.atomic
def crear_producto(
    *,
    codigo: str,
    nombre: str,
    presentacion: str,
    categoria: Categoria,
    stock_disponible: int = 0,
) -> Producto:
    """Alta de un producto. El formato (stock entero >= 0, código único) lo valida el
    serializer y la base lo respalda con restricciones."""
    _validar_categoria_asignable(categoria)
    return Producto.objects.create(
        codigo=codigo.strip(),
        nombre=nombre.strip(),
        presentacion=presentacion.strip(),
        categoria=categoria,
        stock_disponible=stock_disponible,
    )


@transaction.atomic
def editar_producto(*, producto: Producto, categoria: Categoria | None = None, **datos) -> Producto:
    """Edición parcial de los datos del producto (el stock va por actualizar_stock).

    Cambiar a una categoría inactiva da 400 (RN-09). Si el producto ya está en una
    categoría inactiva (solo pasa si está inactivo), se editan los demás datos sin
    cambiarla.
    """
    campos = [campo for campo in PRODUCTO_EDITABLES if datos.get(campo) is not None]
    for campo in campos:
        setattr(producto, campo, datos[campo].strip())
    if categoria is not None and categoria.pk != producto.categoria_id:
        _validar_categoria_asignable(categoria)
        producto.categoria = categoria
        campos.append("categoria")
    if campos:
        producto.save(update_fields=[*campos, "actualizado_en"])
    return producto


@transaction.atomic
def actualizar_stock(*, producto: Producto, stock_disponible: int) -> Producto:
    """Fija el stock disponible (valor absoluto, entero >= 0).

    Bloquea la fila (`select_for_update`) igual que la reserva de stock de los pedidos
    (RN-06), así una actualización y una reserva simultáneas no se pisan.
    """
    bloqueado = Producto.objects.select_for_update().get(pk=producto.pk)
    bloqueado.stock_disponible = stock_disponible
    bloqueado.save(update_fields=["stock_disponible", "actualizado_en"])
    producto.refresh_from_db()
    return producto


@transaction.atomic
def desactivar_producto(*, producto: Producto) -> Producto:
    """Baja lógica (RN-09). Idempotente. Un producto inactivo sale del catálogo, pero
    sigue en los pedidos que ya lo tienen."""
    if producto.activo:
        producto.desactivar()
    return producto


@transaction.atomic
def activar_producto(*, producto: Producto) -> Producto:
    """Deshace la baja lógica. Idempotente.

    Si su categoría está inactiva da 409 (RN-09): una categoría inactiva no tiene
    productos activos.
    """
    if producto.activo:
        return producto
    if not producto.categoria.activo:
        raise ConflictoError(
            CODIGO_BAJA_LOGICA,
            f"No se puede activar {producto.nombre}: su categoría "
            f"{producto.categoria.nombre} está inactiva. Activá la categoría o pasá el "
            "producto a otra categoría primero.",
        )
    producto.activar()
    return producto


# --- listas de precios ----------------------------------------------------------


@transaction.atomic
def crear_lista_precios(*, nombre: str) -> ListaPrecios:
    return ListaPrecios.objects.create(nombre=nombre.strip())


@transaction.atomic
def editar_lista_precios(*, lista: ListaPrecios, nombre: str | None = None) -> ListaPrecios:
    """Edición parcial: solo cambia los campos recibidos."""
    if nombre is not None:
        lista.nombre = nombre.strip()
        lista.save(update_fields=["nombre", "actualizado_en"])
    return lista


@transaction.atomic
def desactivar_lista_precios(*, lista: ListaPrecios) -> ListaPrecios:
    """Baja lógica (RN-09). Idempotente.

    No se puede desactivar una lista asignada a clientes activos (409).
    """
    if not lista.activo:
        return lista
    clientes_activos = selectors.contar_clientes_activos_de_lista(lista)
    if clientes_activos:
        raise ConflictoError(
            CODIGO_BAJA_LOGICA,
            f"No se puede desactivar la lista {lista.nombre}: está asignada a "
            f"{clientes_activos} cliente(s) activo(s). Asignales otra lista o desactivalos "
            "primero.",
        )
    lista.desactivar()
    return lista


@transaction.atomic
def activar_lista_precios(*, lista: ListaPrecios) -> ListaPrecios:
    """Deshace la baja lógica. Idempotente."""
    if not lista.activo:
        lista.activar()
    return lista


def error_lista_asignable(lista: ListaPrecios) -> str | None:
    """RN-09: una lista inactiva no se asigna a un cliente. Mensaje de error o None."""
    if not lista.activo:
        return f"La lista de precios {lista.nombre} está inactiva: elegí una lista activa."
    return None


@transaction.atomic
def guardar_precios(
    *, lista: ListaPrecios, precios: list[tuple[int, Decimal | None]]
) -> tuple[int, int]:
    """Carga, cambia o quita varios precios de una lista en una sola transacción.

    `precios` son pares (id de producto, precio). Un precio None quita el producto de la
    lista. El formato de cada ítem (producto existente, sin repetidos, precio > 0) lo
    valida el serializer antes de llamar acá, y la base lo respalda: si algo falla,
    no se guarda ningún cambio. Devuelve (guardados, quitados).
    """
    quitar = [producto_id for producto_id, precio in precios if precio is None]
    poner = {producto_id: precio for producto_id, precio in precios if precio is not None}

    quitados, _ = Precio.objects.filter(lista=lista, producto_id__in=quitar).delete()

    existentes = {
        p.producto_id: p
        for p in Precio.objects.select_for_update().filter(lista=lista, producto_id__in=poner)
    }
    ahora = timezone.now()  # bulk_update no aplica auto_now
    for producto_id, precio in existentes.items():
        precio.precio = poner[producto_id]
        precio.actualizado_en = ahora
    Precio.objects.bulk_update(existentes.values(), ["precio", "actualizado_en"])
    Precio.objects.bulk_create(
        Precio(lista=lista, producto_id=producto_id, precio=precio)
        for producto_id, precio in poner.items()
        if producto_id not in existentes
    )
    return len(poner), quitados


# --- catálogo (HU-08) -----------------------------------------------------------


def lista_del_catalogo(*, usuario, lista: ListaPrecios | None = None) -> ListaPrecios:
    """Lista de precios con la que `usuario` ve el catálogo (RN-05, RN-12).

    - CLIENTE: siempre la de su comercio; `lista` se ignora (no puede ver otra).
      Si su comercio o su lista están inactivos da 403 (RN-09): un comercio dado de
      baja no ve precios ni pide.
    - ADMIN y OPERADOR: la `lista` elegida, activa o no. El serializer ya exige que
      venga y que exista.
    """
    if usuario.rol != Rol.CLIENTE:
        if lista is None:  # el serializer de filtros lo impide; defensa
            raise ReglaDeNegocioError("RN-05", "Elegí una lista de precios.")
        return lista

    comercio = usuario.cliente
    if not comercio.activo:
        raise AccesoDenegadoError(
            CODIGO_BAJA_LOGICA,
            f"Tu comercio {comercio.nombre_fantasia} está inactivo: no podés ver el catálogo "
            "ni hacer pedidos. Comunicate con la distribuidora.",
        )
    if not comercio.lista_precios.activo:
        raise AccesoDenegadoError(
            CODIGO_BAJA_LOGICA,
            "Tu lista de precios está inactiva: no podés ver el catálogo ni hacer pedidos. "
            "Comunicate con la distribuidora.",
        )
    return comercio.lista_precios
