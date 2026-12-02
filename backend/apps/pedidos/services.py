"""Reglas de negocio (RN-xx) de pedidos, aplicadas dentro de transacciones.

Las reglas lanzan core.exceptions.ReglaDeNegocioError (400), AccesoDenegadoError (403) o
ConflictoError (409). Los errores de un ítem llevan `item`: el id de su producto.
Es la capa más testeada (tests/test_services.py y tests/test_crear_pedido.py).

**Orden de los bloqueos.** Toda operación que bloquea filas lo hace en un orden fijo, así
dos transacciones nunca se esperan en cruz y no hay deadlocks:

- crear_pedido: cliente → productos (por id ascendente) → contador de números.
- cambiar_estado y cambiar_estado_masivo: pedidos (por id ascendente) → productos (por id
  ascendente, solo al marcar NO_ENTREGADO, para devolver el stock).

Las dos secuencias comparten solo los productos, y siempre al final y en el mismo orden.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from django.db import connection, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.catalogo.models import Precio, Producto
from apps.clientes.models import Cliente
from apps.usuarios.models import Rol
from core.exceptions import AccesoDenegadoError, ConflictoError, ReglaDeNegocioError
from core.formato import formatear_pesos

from .fechas import calcular_fecha_entrega, corte_de, llega_al_corte
from .models import (
    CANTIDAD_MAXIMA,
    CANTIDAD_MINIMA,
    PREFIJO_NUMERO,
    PRIMER_NUMERO,
    TRANSICIONES,
    ContadorPedidos,
    EstadoPedido,
    HistorialEstado,
    ItemPedido,
    Pedido,
)

_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def siguiente_numero_pedido(prefijo: str = PREFIJO_NUMERO) -> str:
    """RN-14: devuelve el próximo número correlativo (A-1001, A-1002…).

    Se llama dentro de la transacción que crea el pedido. Bloquea la fila del contador
    hasta que esa transacción termina: una confirmación simultánea espera y toma el
    número siguiente. Si la transacción se revierte, el número se vuelve a usar, así
    que no quedan huecos.
    """
    if not connection.in_atomic_block:
        raise RuntimeError(
            "siguiente_numero_pedido() se tiene que llamar dentro de una transacción."
        )
    # La migración 0002 crea el contador; si falta (por ejemplo, en una base vaciada), se
    # crea acá. ignore_conflicts evita el error si otra transacción lo crea a la par.
    ContadorPedidos.objects.bulk_create(
        [ContadorPedidos(prefijo=prefijo, ultimo=PRIMER_NUMERO - 1)], ignore_conflicts=True
    )
    contador = ContadorPedidos.objects.select_for_update().get(prefijo=prefijo)
    contador.ultimo += 1
    contador.save(update_fields=["ultimo"])
    return f"{prefijo}-{contador.ultimo}"


# --- próxima entrega (para el carrito) -------------------------------------------------


@dataclass(frozen=True)
class ProximaEntrega:
    """Lo que el carrito le muestra al cliente antes de confirmar."""

    fecha_entrega: date
    corte: datetime
    zona: str
    monto_minimo: Decimal
    pedido_existente: Pedido | None


def proxima_entrega(cliente: Cliente, momento: datetime | None = None) -> ProximaEntrega:
    """La entrega a la que iría un pedido confirmado en `momento` (por defecto, ahora).

    Aplica las mismas reglas que crear_pedido, así el carrito avisa lo mismo que va a
    pasar al confirmar: RN-09 (comercio y lista activos, si no 403), RN-02 (fecha y corte;
    zona sin días, 409), RN-01 (mínimo de la zona) y RN-04 (si ya hay un pedido para esa
    fecha). No guarda ni bloquea nada.
    """
    momento = momento or timezone.now()
    _validar_cliente_habilitado(cliente)
    fecha_entrega = calcular_fecha_entrega(cliente.zona, momento)
    return ProximaEntrega(
        fecha_entrega=fecha_entrega,
        corte=corte_de(fecha_entrega, cliente.zona),
        zona=cliente.zona.nombre,
        monto_minimo=cliente.zona.monto_minimo,
        pedido_existente=pedido_activo(cliente, fecha_entrega),
    )


# --- modificación (RN-03) ------------------------------------------------------------


def puede_modificarse(pedido: Pedido, momento: datetime) -> bool:
    """RN-03: un pedido se puede modificar o cancelar solo si está CONFIRMADO y todavía no
    pasó el corte de su fecha de entrega (el instante exacto del corte ya no llega).

    Usa la zona copiada en el pedido, no la actual del cliente. No toca la base.
    """
    return pedido.estado == EstadoPedido.CONFIRMADO and llega_al_corte(
        momento, pedido.fecha_entrega, pedido.zona
    )


# --- crear pedido (HU-09) ---------------------------------------------------------------


@transaction.atomic
def crear_pedido(
    *,
    cliente: Cliente,
    items: Sequence[Mapping],
    creado_por,
    momento: datetime | None = None,
    observaciones: str = "",
) -> Pedido:
    """Confirma un pedido de `cliente`. Cada ítem es {"producto": id, "cantidad": n}.

    Aplica las reglas en este orden y se detiene en la primera que falla:
    RN-09 (cliente y productos habilitados) · RN-05 (precio en la lista) · RN-07
    (cantidades e ítems) · RN-02 (fecha de entrega) · RN-04 (un pedido por fecha) ·
    RN-06 (stock) · RN-08 (total) · RN-01 (mínimo de la zona). Recién después guarda:
    RN-14 (número), el pedido, los ítems con su precio copiado (RN-05), la reserva de
    stock (RN-06) y el alta en el historial (RN-10).

    Todo pasa en una transacción: si una regla falla no queda nada guardado, el stock no
    cambia y el número no se consume. Precios, subtotales o totales que vengan en
    `items` se ignoran (RN-08): solo se leen "producto" y "cantidad".
    """
    momento = momento or timezone.now()

    # Bloquea el cliente: dos pedidos simultáneos del mismo comercio se hacen en fila,
    # así la RN-04 no se puede saltear por una carrera (la base igual lo respalda).
    cliente = (
        Cliente.objects.select_for_update(of=("self",))
        .select_related("zona", "lista_precios")
        .get(pk=cliente.pk)
    )
    _validar_cliente_habilitado(cliente)

    productos = _bloquear_productos({item["producto"] for item in items})
    precios = dict(
        Precio.objects.filter(lista=cliente.lista_precios, producto_id__in=productos).values_list(
            "producto_id", "precio"
        )
    )
    _validar_productos(items, productos, precios)
    _validar_cantidades(items, productos)

    fecha_entrega = calcular_fecha_entrega(cliente.zona, momento)
    _validar_sin_otro_pedido(cliente, fecha_entrega)
    _validar_stock(items, productos)

    renglones = [
        ItemPedido(
            producto=productos[item["producto"]],
            cantidad=item["cantidad"],
            precio_unitario=precios[item["producto"]],
            subtotal=item["cantidad"] * precios[item["producto"]],
        )
        for item in items
    ]
    total = sum((renglon.subtotal for renglon in renglones), Decimal("0.00"))
    _validar_minimo(cliente, total)

    pedido = Pedido.objects.create(
        numero=siguiente_numero_pedido(),
        cliente=cliente,
        zona=cliente.zona,
        creado_por=creado_por,
        fecha_entrega=fecha_entrega,
        estado=EstadoPedido.CONFIRMADO,
        total=total,
        observaciones=observaciones.strip(),
    )
    for renglon in renglones:
        renglon.pedido = pedido
    ItemPedido.objects.bulk_create(renglones)
    _reservar_stock(items, productos)
    HistorialEstado.objects.create(
        pedido=pedido,
        estado_anterior=None,
        estado_nuevo=EstadoPedido.CONFIRMADO,
        usuario=creado_por,
        fecha=momento,
    )
    return pedido


def _validar_cliente_habilitado(cliente: Cliente) -> None:
    """RN-09: un comercio inactivo, o con la lista de precios inactiva, no puede pedir."""
    if not cliente.activo:
        raise AccesoDenegadoError(
            "RN-09",
            f"El comercio {cliente.nombre_fantasia} está inactivo: no se pueden hacer "
            "pedidos a su nombre. Comunicate con la distribuidora.",
        )
    if not cliente.lista_precios.activo:
        raise AccesoDenegadoError(
            "RN-09",
            f"La lista de precios de {cliente.nombre_fantasia} está inactiva: no se pueden "
            "hacer pedidos a su nombre. Comunicate con la distribuidora.",
        )


def _bloquear_productos(ids: set[int]) -> dict[int, Producto]:
    """Bloquea los productos del pedido en orden de id (ver "Orden de los bloqueos").

    Se bloquean antes de validar, así RN-09 y RN-06 ven las mismas filas y nadie cambia
    el stock ni el estado entre la validación y la reserva.
    """
    productos = (
        Producto.objects.select_for_update(of=("self",))
        .select_related("categoria")
        .filter(pk__in=ids)
        .order_by("pk")
    )
    return {producto.pk: producto for producto in productos}


def _validar_productos(
    items: Sequence[Mapping], productos: dict[int, Producto], precios: dict[int, Decimal]
) -> None:
    """RN-09 y RN-05: cada producto existe, está activo, su categoría también y tiene
    precio en la lista del cliente."""
    for item in items:
        producto = productos.get(item["producto"])
        if producto is None:
            raise ReglaDeNegocioError(
                "RN-09", "Uno de los productos elegidos no existe.", item=item["producto"]
            )
        if not producto.activo or not producto.categoria.activo:
            raise ReglaDeNegocioError(
                "RN-09",
                f"{producto.nombre} ya no está disponible: sacalo del pedido.",
                item=item["producto"],
            )
        if producto.pk not in precios:
            raise ReglaDeNegocioError(
                "RN-05",
                f"{producto.nombre} no tiene precio en la lista del comercio: no se puede pedir.",
                item=item["producto"],
            )


def _validar_cantidades(items: Sequence[Mapping], productos: dict[int, Producto]) -> None:
    """RN-07: al menos un ítem, cantidades enteras de 1 a 999 y sin productos repetidos."""
    if not items:
        raise ReglaDeNegocioError("RN-07", "El pedido tiene que tener al menos un producto.")
    vistos: set[int] = set()
    for item in items:
        producto = productos[item["producto"]]
        cantidad = item["cantidad"]
        # type() y no isinstance(): True es un int en Python y no es una cantidad válida.
        if type(cantidad) is not int or not CANTIDAD_MINIMA <= cantidad <= CANTIDAD_MAXIMA:
            raise ReglaDeNegocioError(
                "RN-07",
                f"La cantidad de {producto.nombre} tiene que ser un número entero de "
                f"{CANTIDAD_MINIMA} a {CANTIDAD_MAXIMA}.",
                item=item["producto"],
            )
        if producto.pk in vistos:
            raise ReglaDeNegocioError(
                "RN-07",
                f"{producto.nombre} está repetido en el pedido: dejalo en un solo renglón.",
                item=item["producto"],
            )
        vistos.add(producto.pk)


def pedido_activo(cliente: Cliente, fecha_entrega: date) -> Pedido | None:
    """RN-04: el pedido no cancelado de `cliente` para `fecha_entrega`, si lo hay."""
    return (
        Pedido.objects.filter(cliente=cliente, fecha_entrega=fecha_entrega)
        .exclude(estado=EstadoPedido.CANCELADO)
        .first()
    )


def _validar_sin_otro_pedido(cliente: Cliente, fecha_entrega: date) -> None:
    """RN-04: un solo pedido no cancelado por cliente y fecha de entrega."""
    existente = pedido_activo(cliente, fecha_entrega)
    if existente is not None:
        raise ConflictoError(
            "RN-04",
            f"Ya hay un pedido para el {_describir_fecha(fecha_entrega)}: el "
            f"{existente.numero}. Modificalo para agregar productos.",
        )


def _validar_stock(items: Sequence[Mapping], productos: dict[int, Producto]) -> None:
    """RN-06: no se puede pedir más que el stock disponible.

    El mensaje dice cuánto se puede pedir como máximo (y no "cuánto queda"): es lo que
    el cliente necesita para corregir, y el catálogo no le muestra cantidades.
    """
    for item in items:
        producto = productos[item["producto"]]
        disponible = producto.stock_disponible
        if item["cantidad"] <= disponible:
            continue
        if disponible == 0:
            detalle = f"{producto.nombre} se quedó sin stock: sacalo del pedido."
        else:
            bultos = "bulto" if disponible == 1 else "bultos"
            detalle = f"Solo podés pedir hasta {disponible} {bultos} de {producto.nombre}."
        raise ReglaDeNegocioError("RN-06", detalle, item=item["producto"])


def _validar_minimo(cliente: Cliente, total: Decimal) -> None:
    """RN-01: el total tiene que ser mayor o igual al mínimo de la zona del cliente."""
    minimo = cliente.zona.monto_minimo
    if total < minimo:
        raise ReglaDeNegocioError(
            "RN-01",
            f"El pedido mínimo de {cliente.zona.nombre} es {formatear_pesos(minimo)}. "
            f"Faltan {formatear_pesos(minimo - total)}.",
        )


def _reservar_stock(items: Sequence[Mapping], productos: dict[int, Producto]) -> None:
    """RN-06: descuenta lo pedido. Las filas ya están bloqueadas desde la validación."""
    for item in items:
        productos[item["producto"]].stock_disponible -= item["cantidad"]
    Producto.objects.bulk_update(
        [productos[item["producto"]] for item in items], ["stock_disponible"]
    )


# --- cambio de estado (HU-13) ----------------------------------------------------------

ROLES_QUE_CAMBIAN_ESTADO = (Rol.ADMIN, Rol.OPERADOR)


@transaction.atomic
def cambiar_estado(
    pedido: Pedido,
    nuevo_estado: str,
    usuario,
    motivo: str | None = None,
    *,
    momento: datetime | None = None,
) -> Pedido:
    """RN-10: pasa `pedido` a `nuevo_estado` y lo registra en el historial.

    - Solo ADMIN y OPERADOR (si no, 403 RN-10).
    - Las cancelaciones todavía no van por acá (400 RN-10); llegan con RN-03 y RN-11.
    - La transición tiene que estar en `TRANSICIONES`, la misma tabla de la que sale el
      CHECK del historial en la base. Si no, 409 RN-10 con `estado_actual` y `permitidos`.
      Quedarse en el mismo estado no es una transición: también es 409.
    - NO_ENTREGADO devuelve el stock reservado (RN-06).

    Bloquea el pedido antes de leer su estado: si dos operadores lo cambian a la vez, el
    segundo espera y valida contra el estado que dejó el primero.
    """
    _validar_quien_cambia(usuario)
    _validar_destino(nuevo_estado)
    (pedido,) = _bloquear_pedidos([pedido.pk])
    if _no_pueden_cambiar([pedido], nuevo_estado):
        raise ConflictoError(
            "RN-10",
            _detalle_transicion_invalida(pedido, nuevo_estado),
            extra={
                "estado_actual": pedido.estado,
                "permitidos": _permitidos(pedido.estado),
            },
        )
    _aplicar_cambio([pedido], nuevo_estado, usuario, (motivo or "").strip(), momento)
    return pedido


@transaction.atomic
def cambiar_estado_masivo(
    ids: Sequence[int], nuevo_estado: str, usuario, *, momento: datetime | None = None
) -> list[Pedido]:
    """RN-10 para varios pedidos a la vez: todos o ninguno.

    Mismas reglas que cambiar_estado. Si alguno no puede pasar a `nuevo_estado`, no
    cambia ninguno y el 409 lista todos los que fallan en `pedidos` (id, número, estado
    actual y permitidos), así el operador los saca de la selección de una vez.
    Los ids tienen que existir y no repetirse (lo valida el serializer).
    """
    _validar_quien_cambia(usuario)
    _validar_destino(nuevo_estado)
    pedidos = _bloquear_pedidos(ids)
    if len(pedidos) != len(set(ids)):
        raise Pedido.DoesNotExist("Alguno de los pedidos no existe.")
    rechazados = _no_pueden_cambiar(pedidos, nuevo_estado)
    if rechazados:
        raise ConflictoError(
            "RN-10",
            _detalle_masivo_invalido(rechazados, nuevo_estado),
            extra={
                "pedidos": [
                    {
                        "id": p.pk,
                        "numero": p.numero,
                        "estado_actual": p.estado,
                        "permitidos": _permitidos(p.estado),
                    }
                    for p in rechazados
                ]
            },
        )
    _aplicar_cambio(pedidos, nuevo_estado, usuario, "", momento)
    return pedidos


def _validar_quien_cambia(usuario) -> None:
    """RN-10: solo Administrador y Operador avanzan estados."""
    if usuario.rol not in ROLES_QUE_CAMBIAN_ESTADO:
        raise AccesoDenegadoError(
            "RN-10", "Solo un administrador o un operador puede cambiar el estado de un pedido."
        )


def _validar_destino(nuevo_estado: str) -> None:
    """Las cancelaciones (RN-03 y RN-11) todavía no se hacen con el cambio de estado."""
    if nuevo_estado == EstadoPedido.CANCELADO:
        raise ReglaDeNegocioError(
            "RN-10",
            "Cancelar un pedido todavía no está disponible. Por ahora el cambio de estado "
            "solo pasa pedidos a En preparación, Despachado, Entregado o No entregado.",
        )


def _bloquear_pedidos(ids_pedidos: Sequence[int]) -> list[Pedido]:
    """Bloquea los pedidos en orden de id (ver "Orden de los bloqueos") y los devuelve
    con el estado ya bloqueado: nadie lo cambia hasta que termine la transacción."""
    return list(
        Pedido.objects.select_for_update(of=("self",)).filter(pk__in=ids_pedidos).order_by("pk")
    )


def _permitidos(estado: str) -> list[str]:
    """Los estados a los que puede pasar `estado`, según TRANSICIONES (la tabla del CHECK)."""
    return [str(siguiente) for siguiente in TRANSICIONES[EstadoPedido(estado)]]


def _no_pueden_cambiar(pedidos: Sequence[Pedido], nuevo_estado: str) -> list[Pedido]:
    """RN-10: los pedidos para los que `estado → nuevo_estado` no está en TRANSICIONES."""
    return [p for p in pedidos if nuevo_estado not in _permitidos(p.estado)]


def _nombre_estado(estado: str) -> str:
    """Ejemplo: «En preparación»."""
    return f"«{EstadoPedido(estado).label}»"


def _enumerar(partes: Sequence[str], conjuncion: str = "y") -> str:
    """["a", "b", "c"] → "a, b y c"."""
    if len(partes) == 1:
        return partes[0]
    return f"{', '.join(partes[:-1])} {conjuncion} {partes[-1]}"


def _detalle_transicion_invalida(pedido: Pedido, nuevo_estado: str) -> str:
    actual = _nombre_estado(pedido.estado)
    if pedido.estado == nuevo_estado:
        return f"El pedido {pedido.numero} ya está {actual}."
    permitidos = _permitidos(pedido.estado)
    if permitidos:
        siguiente = _enumerar([_nombre_estado(e) for e in permitidos], "o")
        despues = f"Desde {actual} solo puede pasar a {siguiente}."
    else:
        despues = f"{actual} es un estado final."
    return (
        f"El pedido {pedido.numero} está {actual}: no se puede pasar a "
        f"{_nombre_estado(nuevo_estado)}. {despues}"
    )


def _detalle_masivo_invalido(rechazados: Sequence[Pedido], nuevo_estado: str) -> str:
    destino = _nombre_estado(nuevo_estado)
    lista = _enumerar([f"{p.numero} ({_nombre_estado(p.estado)})" for p in rechazados])
    if len(rechazados) == 1:
        inicio = f"El pedido {lista} no puede pasar a {destino}"
        accion = "Sacalo"
    else:
        inicio = f"{len(rechazados)} pedidos no pueden pasar a {destino}: {lista}"
        accion = "Sacalos"
    return f"{inicio}. {accion} de la selección para cambiar los demás. No se cambió ninguno."


def _aplicar_cambio(
    pedidos: Sequence[Pedido],
    nuevo_estado: str,
    usuario,
    motivo: str,
    momento: datetime | None,
) -> None:
    """Guarda el nuevo estado y una fila de historial por pedido. Los pedidos ya están
    bloqueados y validados."""
    momento = momento or timezone.now()
    if nuevo_estado == EstadoPedido.NO_ENTREGADO:
        _devolver_stock(pedidos)
    historial = []
    for pedido in pedidos:
        historial.append(
            HistorialEstado(
                pedido=pedido,
                estado_anterior=pedido.estado,
                estado_nuevo=nuevo_estado,
                usuario=usuario,
                fecha=momento,
                motivo=motivo,
            )
        )
        pedido.estado = nuevo_estado
        pedido.actualizado_en = timezone.now()
    Pedido.objects.bulk_update(pedidos, ["estado", "actualizado_en"])
    HistorialEstado.objects.bulk_create(historial)


def _devolver_stock(pedidos: Sequence[Pedido]) -> None:
    """RN-06: suma al stock lo que tenían reservado los pedidos. Bloquea los productos
    después de los pedidos y en orden de id (ver "Orden de los bloqueos")."""
    cantidades = dict(
        ItemPedido.objects.filter(pedido__in=pedidos)
        .values("producto_id")
        .annotate(total=Sum("cantidad"))
        .values_list("producto_id", "total")
    )
    productos = _bloquear_productos(set(cantidades))
    for producto_id, cantidad in cantidades.items():
        productos[producto_id].stock_disponible += cantidad
    Producto.objects.bulk_update(productos.values(), ["stock_disponible"])


def _describir_fecha(fecha: date) -> str:
    """Ejemplo: "martes 8/12"."""
    return f"{_DIAS[fecha.weekday()]} {fecha.day}/{fecha.month}"
