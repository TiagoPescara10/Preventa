"""Reglas de negocio (RN-xx) de pedidos, aplicadas dentro de transacciones.

Las reglas lanzan core.exceptions.ReglaDeNegocioError (400), AccesoDenegadoError (403) o
ConflictoError (409). Los errores de un ítem llevan `item`: el id de su producto.
Es la capa más testeada (tests/test_services.py y tests/test_crear_pedido.py).

**Orden de los bloqueos.** Toda operación que bloquea filas lo hace en un orden fijo, así
dos transacciones nunca se esperan en cruz y no hay deadlocks:

- crear_pedido: cliente → productos (por id ascendente) → contador de números.
- cambiar_estado, cambiar_estado_masivo, modificar_pedido y cancelar_pedido: pedidos (por
  id ascendente) → productos (por id ascendente: los del pedido para devolver el stock al
  marcar NO_ENTREGADO o cancelar, o los viejos y los nuevos al modificar).

Las dos secuencias comparten solo los productos, y siempre al final y en el mismo orden.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from django.db import connection, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.catalogo.models import ListaPrecios, Precio, Producto
from apps.clientes.models import Cliente, Zona
from apps.usuarios.models import Rol
from core.exceptions import AccesoDenegadoError, ConflictoError, ReglaDeNegocioError
from core.formato import formatear_pesos

from .fechas import ZONA_HORARIA, calcular_fecha_entrega, corte_de, llega_al_corte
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
    ModificacionPedido,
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

    Usa la zona copiada en el pedido, no la actual del cliente. No toca la base. Es la
    misma condición que aplican modificar_pedido y cancelar_pedido (para la cancelación
    libre; después del corte rige RN-11, ver puede_cancelarse).
    """
    return _por_que_no_se_modifica(pedido, momento, "modificar") is None


def _por_que_no_se_modifica(pedido: Pedido, momento: datetime, accion: str) -> str | None:
    """RN-03: el motivo por el que `pedido` ya no se puede `accion` (modificar o cancelar)
    libremente, o None si todavía se puede."""
    if pedido.estado != EstadoPedido.CONFIRMADO:
        return (
            f"El pedido {pedido.numero} está {_nombre_estado(pedido.estado)}: solo se puede "
            f"{accion} mientras está «Confirmado»."
        )
    if not llega_al_corte(momento, pedido.fecha_entrega, pedido.zona):
        corte = _describir_corte(corte_de(pedido.fecha_entrega, pedido.zona))
        return f"Ya pasó el corte del pedido {pedido.numero} ({corte}): ya no se puede {accion}."
    return None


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
    precios = _precios_vigentes(cliente.lista_precios, set(productos))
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
    total = _total(renglones)
    _validar_minimo(cliente.zona, total)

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


def _precios_vigentes(lista: ListaPrecios, ids: set[int]) -> dict[int, Decimal]:
    """RN-05: el precio de cada producto en la lista del cliente (los que no tienen precio
    no aparecen)."""
    return dict(
        Precio.objects.filter(lista=lista, producto_id__in=ids).values_list("producto_id", "precio")
    )


def _total(renglones: Sequence[ItemPedido]) -> Decimal:
    """RN-08: el total es la suma de los subtotales."""
    return sum((renglon.subtotal for renglon in renglones), Decimal("0.00"))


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


def _validar_stock(
    items: Sequence[Mapping],
    productos: dict[int, Producto],
    reservado: Mapping[int, int] | None = None,
) -> None:
    """RN-06: no se puede pedir más que el stock disponible.

    `reservado` es lo que el pedido ya tiene reservado de cada producto (al modificar):
    se puede llegar hasta el stock más eso, así solo se exige stock para la diferencia.
    El mensaje dice cuánto se puede pedir como máximo (y no "cuánto queda"): es lo que
    el cliente necesita para corregir, y el catálogo no le muestra cantidades.
    """
    reservado = reservado or {}
    for item in items:
        producto = productos[item["producto"]]
        disponible = producto.stock_disponible + reservado.get(producto.pk, 0)
        if item["cantidad"] <= disponible:
            continue
        if disponible == 0:
            detalle = f"{producto.nombre} se quedó sin stock: sacalo del pedido."
        else:
            bultos = "bulto" if disponible == 1 else "bultos"
            detalle = f"Solo podés pedir hasta {disponible} {bultos} de {producto.nombre}."
        raise ReglaDeNegocioError("RN-06", detalle, item=item["producto"])


def _validar_minimo(zona: Zona, total: Decimal) -> None:
    """RN-01: el total tiene que ser mayor o igual al mínimo de la zona (la del cliente al
    crear; la copiada en el pedido al modificar)."""
    minimo = zona.monto_minimo
    if total < minimo:
        raise ReglaDeNegocioError(
            "RN-01",
            f"El pedido mínimo de {zona.nombre} es {formatear_pesos(minimo)}. "
            f"Faltan {formatear_pesos(minimo - total)}.",
        )


def _reservar_stock(items: Sequence[Mapping], productos: dict[int, Producto]) -> None:
    """RN-06: descuenta lo pedido. Las filas ya están bloqueadas desde la validación."""
    _ajustar_stock(productos, {item["producto"]: item["cantidad"] for item in items})


def _ajustar_stock(productos: dict[int, Producto], diferencias: Mapping[int, int]) -> None:
    """RN-06: reserva (diferencia positiva) o devuelve (negativa) stock de cada producto.
    Los productos tienen que estar bloqueados."""
    cambiados = []
    for producto_id, diferencia in diferencias.items():
        if diferencia:
            productos[producto_id].stock_disponible -= diferencia
            cambiados.append(productos[producto_id])
    Producto.objects.bulk_update(cambiados, ["stock_disponible"])


# --- cambio de estado (HU-13) ----------------------------------------------------------

ROLES_QUE_CAMBIAN_ESTADO = (Rol.ADMIN, Rol.OPERADOR)
# RN-06: al cancelar o marcar NO_ENTREGADO se devuelve el stock reservado.
ESTADOS_QUE_DEVUELVEN_STOCK = (EstadoPedido.NO_ENTREGADO, EstadoPedido.CANCELADO)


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
    - Las cancelaciones no van por acá (400 RN-10): se hacen con cancelar_pedido, que
      aplica las reglas del corte (RN-03 y RN-11) y el motivo.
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
    _validar_transicion(pedido, nuevo_estado)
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
    """Las cancelaciones (RN-03 y RN-11) no se hacen con el cambio de estado: tienen un solo
    camino, cancelar_pedido, con sus reglas de corte, rol y motivo."""
    if nuevo_estado == EstadoPedido.CANCELADO:
        raise ReglaDeNegocioError(
            "RN-10",
            "Los pedidos se cancelan con «Cancelar pedido», que pide el motivo cuando hace "
            "falta. El cambio de estado solo pasa pedidos a En preparación, Despachado, "
            "Entregado o No entregado.",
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


def _validar_transicion(pedido: Pedido, nuevo_estado: str) -> None:
    """RN-10: 409 con `estado_actual` y `permitidos` si `estado → nuevo_estado` no está en
    TRANSICIONES (la tabla del CHECK de la base)."""
    if _no_pueden_cambiar([pedido], nuevo_estado):
        raise ConflictoError(
            "RN-10",
            _detalle_transicion_invalida(pedido, nuevo_estado),
            extra={
                "estado_actual": pedido.estado,
                "permitidos": _permitidos(pedido.estado),
            },
        )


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
    if nuevo_estado in ESTADOS_QUE_DEVUELVEN_STOCK:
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
    _ajustar_stock(productos, {pid: -cantidad for pid, cantidad in cantidades.items()})


# --- modificar y cancelar (HU-12 y HU-14) ----------------------------------------------


@transaction.atomic
def modificar_pedido(
    pedido: Pedido,
    items: Sequence[Mapping],
    usuario,
    momento: datetime | None = None,
) -> Pedido:
    """Reemplaza los ítems de `pedido` por `items` (cada uno {"producto": id, "cantidad": n}).

    Aplica las reglas en este orden y se detiene en la primera que falla:
    RN-03 (el CLIENTE solo los suyos; CONFIRMADO y antes del corte, para los tres roles) ·
    RN-09 (comercio y lista activos) · RN-09 y RN-05 (productos nuevos o con otra cantidad:
    activos y con precio en la lista) · RN-07 (cantidades e ítems) · RN-06 (stock para la
    diferencia) · RN-08 (total) · RN-01 (mínimo de la zona del pedido).

    Un ítem sin cambios (mismo producto y cantidad) conserva su precio, aunque el producto
    se haya desactivado o la lista haya cambiado (RN-05 y RN-09); los nuevos o con otra
    cantidad toman el precio vigente. El stock se ajusta solo por la diferencia (RN-06).
    La fecha de entrega y el número no cambian. Si nada cambió, no guarda nada; si no,
    deja una fila en ModificacionPedido con quién, cuándo y qué cambió.

    Bloquea el pedido y después los productos viejos y nuevos en orden de id (ver "Orden
    de los bloqueos"): una cancelación o un cambio de estado simultáneo espera.
    """
    momento = momento or timezone.now()
    (pedido,) = _bloquear_pedidos([pedido.pk])
    _validar_dueno(pedido, usuario, "modificar")
    if motivo := _por_que_no_se_modifica(pedido, momento, "modificar"):
        raise ConflictoError("RN-03", motivo)
    cliente = Cliente.objects.select_related("zona", "lista_precios").get(pk=pedido.cliente_id)
    _validar_cliente_habilitado(cliente)

    actuales = {item.producto_id: item for item in pedido.items.all()}
    productos = _bloquear_productos(set(actuales) | {item["producto"] for item in items})
    cambiados = [item for item in items if _cambia(item, actuales)]
    precios = _precios_vigentes(cliente.lista_precios, {item["producto"] for item in cambiados})
    _validar_productos(cambiados, productos, precios)
    _validar_cantidades(items, productos)
    reservado = {producto_id: item.cantidad for producto_id, item in actuales.items()}
    _validar_stock(items, productos, reservado)

    nuevas = {item["producto"]: item["cantidad"] for item in items}
    diferencias = {
        producto_id: nuevas.get(producto_id, 0) - reservado.get(producto_id, 0)
        for producto_id in sorted(set(nuevas) | set(reservado))
    }
    if not any(diferencias.values()):
        return pedido

    renglones = [
        ItemPedido(
            pedido=pedido,
            producto=productos[item["producto"]],
            cantidad=item["cantidad"],
            precio_unitario=precios[item["producto"]],
            subtotal=item["cantidad"] * precios[item["producto"]],
        )
        for item in cambiados
    ]
    sin_cambios = [actuales[item["producto"]] for item in items if item not in cambiados]
    total = _total([*sin_cambios, *renglones])
    _validar_minimo(pedido.zona, total)

    ItemPedido.objects.filter(pedido=pedido).exclude(
        producto_id__in=[item.producto_id for item in sin_cambios]
    ).delete()
    ItemPedido.objects.bulk_create(renglones)
    _ajustar_stock(productos, diferencias)
    total_anterior = pedido.total
    pedido.total = total
    pedido.save(update_fields=["total", "actualizado_en"])
    ModificacionPedido.objects.create(
        pedido=pedido,
        usuario=usuario,
        fecha=momento,
        total_anterior=total_anterior,
        total_nuevo=total,
        cambios=[
            {
                "producto": producto_id,
                "nombre": productos[producto_id].nombre,
                "antes": reservado.get(producto_id, 0),
                "despues": nuevas.get(producto_id, 0),
            }
            for producto_id, diferencia in diferencias.items()
            if diferencia
        ],
    )
    return pedido


def _cambia(item: Mapping, actuales: Mapping[int, ItemPedido]) -> bool:
    """Si el ítem es nuevo o cambia la cantidad (en ese caso toma el precio vigente)."""
    actual = actuales.get(item["producto"])
    # type() y no ==: True == 1 en Python, y True no es una cantidad (lo rechaza RN-07).
    return (
        actual is None or type(item["cantidad"]) is not int or actual.cantidad != item["cantidad"]
    )


@transaction.atomic
def cancelar_pedido(
    pedido: Pedido,
    usuario,
    momento: datetime | None = None,
    motivo: str | None = None,
) -> Pedido:
    """Cancela `pedido`, devuelve su stock (RN-06) y lo registra en el historial con el
    motivo.

    - La transición a CANCELADO tiene que estar en TRANSICIONES (RN-10): un pedido
      DESPACHADO, ENTREGADO, NO_ENTREGADO o ya cancelado responde 409.
    - CONFIRMADO y antes del corte (RN-03): el CLIENTE (solo los suyos), ADMIN u
      OPERADOR; el motivo es opcional.
    - Después del corte, o EN_PREPARACION aunque falte para el corte (RN-11, como en el
      diagrama): solo ADMIN y con motivo. El CLIENTE recibe 409 RN-03 (el pedido quedó
      bloqueado para él), el OPERADOR 403 RN-11 y, sin motivo, 400 RN-11.

    Usa el mismo camino que cambiar_estado (bloqueo, validación de la transición,
    historial y devolución del stock); acá se suman solo las reglas de corte, rol y motivo.
    """
    momento = momento or timezone.now()
    motivo = (motivo or "").strip()
    (pedido,) = _bloquear_pedidos([pedido.pk])
    _validar_dueno(pedido, usuario, "cancelar")
    _validar_transicion(pedido, EstadoPedido.CANCELADO)
    if _por_que_no_se_modifica(pedido, momento, "cancelar"):
        _validar_cancelacion_administrativa(pedido, usuario, momento, motivo)
    _aplicar_cambio([pedido], EstadoPedido.CANCELADO, usuario, motivo, momento)
    return pedido


def puede_cancelarse(pedido: Pedido, usuario, momento: datetime) -> bool:
    """Si `usuario` puede cancelar `pedido` en `momento` (para el detalle del pedido). Es la
    misma decisión que toma cancelar_pedido, salvo el motivo, que el usuario escribe al
    cancelar. No toca la base."""
    if EstadoPedido.CANCELADO not in _permitidos(pedido.estado):
        return False
    if _por_que_no_se_modifica(pedido, momento, "cancelar") is None:
        return True
    return usuario.rol == Rol.ADMIN


def _validar_dueno(pedido: Pedido, usuario, accion: str) -> None:
    """RN-03: el CLIENTE solo toca los pedidos de su comercio. La vista ya responde 404 a
    un pedido ajeno (RN-12); esto es el respaldo del servicio."""
    if usuario.rol == Rol.CLIENTE and pedido.cliente_id != usuario.cliente_id:
        raise AccesoDenegadoError("RN-03", f"Solo podés {accion} los pedidos de tu comercio.")


def _validar_cancelacion_administrativa(
    pedido: Pedido, usuario, momento: datetime, motivo: str
) -> None:
    """RN-11: pasado el corte, o con el pedido en preparación, solo cancela el ADMIN y con
    motivo."""
    if usuario.rol == Rol.CLIENTE:
        raise ConflictoError(
            "RN-03",
            f"{_por_que_no_se_modifica(pedido, momento, 'cancelar')} "
            "Si necesitás cancelarlo, comunicate con la distribuidora.",
        )
    if usuario.rol != Rol.ADMIN:
        raise AccesoDenegadoError(
            "RN-11",
            "Pasado el corte, o con el pedido en preparación, solo un administrador puede "
            "cancelarlo.",
        )
    if not motivo:
        raise ReglaDeNegocioError(
            "RN-11",
            "Escribí el motivo de la cancelación: es obligatorio pasado el corte o con el "
            "pedido en preparación.",
        )


def _describir_corte(corte: datetime) -> str:
    """Ejemplo: "lunes 7/12 a las 18:00"."""
    local = corte.astimezone(ZONA_HORARIA)
    return f"{_describir_fecha(local.date())} a las {local:%H:%M}"


def _describir_fecha(fecha: date) -> str:
    """Ejemplo: "martes 8/12"."""
    return f"{_DIAS[fecha.weekday()]} {fecha.day}/{fecha.month}"
