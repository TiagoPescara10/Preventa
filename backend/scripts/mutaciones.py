"""Pruebas de mutación de pedidos: comprueba que los tests detectan errores reales.

Para cada mutación reemplaza un fragmento del código por una versión con un error y corre
los tests del grupo con `pytest -x`: alcanza con que falle uno para saber que la mutación
se detecta, y se anota cuál fue. Una mutación que no hace fallar ningún test indica un
hueco en las pruebas (salvo las marcadas como equivalentes, que no cambian el
comportamiento).

Uso, desde backend/ y con Postgres disponible (puerto 5433):

    .venv/bin/python scripts/mutaciones.py                    # todos los grupos
    .venv/bin/python scripts/mutaciones.py panel              # un grupo
    .venv/bin/python scripts/mutaciones.py estados fechas     # algunos grupos
    .venv/bin/python scripts/mutaciones.py -m "RN-11"         # las que tienen el texto en el nombre
    .venv/bin/python scripts/mutaciones.py --listar           # grupos y nombres, sin correr nada
    .venv/bin/python scripts/mutaciones.py -j 1               # sin paralelismo

Imprime una tabla en Markdown por grupo (las de docs/pruebas.md) y termina con código 1 si
alguna mutación no equivalente sobrevive.

**Cómo corre.** Cada worker trabaja sobre su propia copia del backend en un directorio
temporal y con su propia base de tests, así dos workers nunca mutan el mismo archivo ni
comparten datos, y los tests de concurrencia de uno no ven las filas del otro. El código
del repo no se modifica nunca: la mutación se escribe en la copia del worker y se restaura
ahí mismo al terminar cada corrida. Antes de cada corrida la base del worker se clona de
una plantilla ya migrada (`CREATE DATABASE ... TEMPLATE`), que tarda menos de un segundo, y
pytest la usa con `--reuse-db`. No se reutiliza la base de la corrida anterior porque los
tests con `transaction=True` vacían las tablas al terminar, incluidos los datos que cargan
las migraciones.

**Chequeos previos.** Antes de mutar comprueba que cada fragmento aparece una sola vez en
su archivo. Los tests de cada grupo se corren también sin mutaciones, a la par de las
primeras mutaciones: si alguno falla, la corrida se corta sin informar resultados. Al final
comprueba que los archivos del repo no cambiaron.

**Paralelismo.** Con varios workers, un test de concurrencia puede no llegar a provocar la
carrera por la carga de la máquina, y una mutación de bloqueos sobreviviría por azar. Por
eso las que sobreviven se repiten solas, sin otros workers, antes de darlas por no
detectadas.
"""

import argparse
import hashlib
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Mutacion:
    nombre: str
    original: str  # fragmento del código que se reemplaza (tiene que aparecer una sola vez)
    mutado: str
    equivalente: bool = False  # no cambia el comportamiento: ningún test puede detectarla
    archivo: str | None = None  # si muta otro archivo que el del grupo (relativo a backend/)


@dataclass(frozen=True)
class Grupo:
    archivo: str  # relativo a backend/
    tests: str  # lo que se le pasa a pytest
    mutaciones: list[Mutacion]

    def archivo_de(self, mutacion: Mutacion) -> str:
        return mutacion.archivo or self.archivo

    def archivos(self) -> list[str]:
        """El archivo del grupo y los otros que mutan algunas de sus mutaciones."""
        otros = {m.archivo for m in self.mutaciones if m.archivo} - {self.archivo}
        return [self.archivo, *sorted(otros)]


SERVICIOS = Grupo(
    archivo="apps/pedidos/services.py",
    tests="apps/pedidos",
    mutaciones=[
        Mutacion(
            "Sin `select_for_update` en los productos",
            'Producto.objects.select_for_update(of=("self",))',
            "Producto.objects",
        ),
        Mutacion(
            "Sin bloqueo del cliente",
            'Cliente.objects.select_for_update(of=("self",))',
            "Cliente.objects",
        ),
        Mutacion(
            "RN-01: `>=` cambiado por `>` en el mínimo",
            "if total < minimo:",
            "if total <= minimo:",
        ),
        Mutacion(
            "RN-02: fecha de entrega = día del pedido",
            "fecha_entrega = calcular_fecha_entrega(cliente.zona, momento)\n"
            "    _validar_sin_otro_pedido",
            "fecha_entrega = momento.date()\n    _validar_sin_otro_pedido",
        ),
        Mutacion(
            "RN-04: cuenta también los pedidos cancelados",
            ".exclude(estado=EstadoPedido.CANCELADO)",
            "",
        ),
        Mutacion(
            "RN-04: sin el chequeo",
            "    _validar_sin_otro_pedido(cliente, fecha_entrega)\n",
            "",
        ),
        Mutacion(
            "RN-05: toma el precio de cualquier lista",
            "Precio.objects.filter(lista=lista, producto_id__in=ids)",
            "Precio.objects.filter(producto_id__in=ids)",
        ),
        Mutacion(
            "RN-06: `<=` cambiado por `<` en el stock",
            'if item["cantidad"] <= disponible:',
            'if item["cantidad"] < disponible:',
        ),
        Mutacion(
            "RN-06: no reserva el stock",
            "    _reservar_stock(items, productos)\n",
            "",
        ),
        Mutacion(
            "RN-06: informa la posición del ítem en vez del id del producto",
            'raise ReglaDeNegocioError("RN-06", detalle, item=item["producto"])',
            'raise ReglaDeNegocioError("RN-06", detalle, item=items.index(item))',
        ),
        Mutacion(
            "RN-06: el error no informa el ítem",
            'raise ReglaDeNegocioError("RN-06", detalle, item=item["producto"])',
            'raise ReglaDeNegocioError("RN-06", detalle)',
        ),
        Mutacion(
            "RN-07: el tope 999 queda excluido",
            "CANTIDAD_MINIMA <= cantidad <= CANTIDAD_MAXIMA",
            "CANTIDAD_MINIMA <= cantidad < CANTIDAD_MAXIMA",
        ),
        Mutacion(
            "RN-07: sin chequeo de número entero",
            "type(cantidad) is not int or ",
            "",
        ),
        Mutacion(
            "RN-07: sin chequeo de productos repetidos",
            "if producto.pk in vistos:",
            "if False:",
        ),
        Mutacion(
            "RN-07: sin chequeo de pedido vacío",
            "if not items:",
            "if False:",
        ),
        Mutacion(
            "RN-08: el total arranca en $1 en vez de $0",
            'renglones), Decimal("0.00"))',
            'renglones), Decimal("1.00"))',
        ),
        Mutacion(
            "RN-09: sin chequeo de categoría inactiva",
            " or not producto.categoria.activo",
            "",
        ),
        Mutacion(
            "RN-09: sin chequeo de cliente inactivo",
            "if not cliente.activo:",
            "if False:",
        ),
        Mutacion(
            "RN-09: sin chequeo de lista inactiva",
            "if not cliente.lista_precios.activo:",
            "if False:",
        ),
        Mutacion(
            "Orden: RN-06 antes que RN-04",
            "    _validar_sin_otro_pedido(cliente, fecha_entrega)\n"
            "    _validar_stock(items, productos)\n",
            "    _validar_stock(items, productos)\n"
            "    _validar_sin_otro_pedido(cliente, fecha_entrega)\n",
        ),
    ],
)

ESTADOS = Grupo(
    archivo="apps/pedidos/services.py",
    tests="apps/pedidos/tests/test_cambiar_estado.py",
    mutaciones=[
        Mutacion(
            "Sin `select_for_update` en los pedidos",
            'Pedido.objects.select_for_update(of=("self",))',
            "Pedido.objects",
        ),
        Mutacion(
            "Bloquea los pedidos sin orden de id",
            '.filter(pk__in=ids_pedidos).order_by("pk")',
            ".filter(pk__in=ids_pedidos)",
        ),
        Mutacion(
            "RN-10: acepta cualquier transición",
            "if nuevo_estado not in _permitidos(p.estado)",
            "if False",
        ),
        Mutacion(
            "RN-10: acepta quedarse en el mismo estado",
            "if nuevo_estado not in _permitidos(p.estado)",
            "if nuevo_estado not in _permitidos(p.estado) and nuevo_estado != p.estado",
        ),
        Mutacion(
            "RN-10: el individual no valida la transición",
            "if _no_pueden_cambiar([pedido], nuevo_estado):",
            "if False:",
        ),
        Mutacion(
            "RN-10: un cliente puede cambiar el estado",
            "if usuario.rol not in ROLES_QUE_CAMBIAN_ESTADO:",
            "if False:",
        ),
        Mutacion(
            "RN-10: no guarda el historial",
            "    HistorialEstado.objects.bulk_create(historial)\n",
            "",
        ),
        Mutacion(
            "RN-10: el historial no guarda el motivo",
            "                motivo=motivo,\n",
            "",
        ),
        Mutacion(
            "RN-10: el masivo cambia los que puede (parcial)",
            "    if rechazados:\n",
            "    if rechazados and len(rechazados) == len(pedidos):\n",
        ),
        Mutacion(
            "RN-10: el masivo informa solo el primer pedido que falla",
            "                    for p in rechazados\n",
            "                    for p in rechazados[:1]\n",
        ),
        Mutacion(
            "Acepta cancelaciones",
            "if nuevo_estado == EstadoPedido.CANCELADO:",
            "if False:",
        ),
        Mutacion(
            "RN-06: NO_ENTREGADO no devuelve el stock",
            "        _devolver_stock(pedidos)\n",
            "        pass\n",
        ),
        Mutacion(
            "RN-06: devuelve el stock con cualquier cambio",
            "if nuevo_estado in ESTADOS_QUE_DEVUELVEN_STOCK:",
            "if True:",
        ),
        Mutacion(
            "RN-06: devuelve el stock de todos los pedidos",
            "ItemPedido.objects.filter(pedido__in=pedidos)",
            "ItemPedido.objects.all()",
        ),
    ],
)

MODIFICACION = Grupo(
    archivo="apps/pedidos/services.py",
    tests="apps/pedidos/tests/test_modificar_cancelar.py",
    mutaciones=[
        Mutacion(
            "RN-03: se modifica y cancela libremente después del corte",
            "if not llega_al_corte(momento, pedido.fecha_entrega, pedido.zona):",
            "if False:",
        ),
        Mutacion(
            "RN-03: se modifica un pedido que no está CONFIRMADO",
            "    if pedido.estado != EstadoPedido.CONFIRMADO:\n        return (",
            "    if False:\n        return (",
        ),
        Mutacion(
            "RN-03: el cliente toca pedidos ajenos",
            "if usuario.rol == Rol.CLIENTE and pedido.cliente_id != usuario.cliente_id:",
            "if False:",
        ),
        Mutacion(
            "Modificar sin bloquear el pedido",
            "    (pedido,) = _bloquear_pedidos([pedido.pk])\n"
            '    _validar_dueno(pedido, usuario, "modificar")',
            '    _validar_dueno(pedido, usuario, "modificar")',
        ),
        Mutacion(
            "Cancelar sin bloquear el pedido",
            "    (pedido,) = _bloquear_pedidos([pedido.pk])\n"
            '    _validar_dueno(pedido, usuario, "cancelar")',
            '    _validar_dueno(pedido, usuario, "cancelar")',
        ),
        Mutacion(
            "RN-09: no valida el comercio al modificar",
            "get(pk=pedido.cliente_id)\n    _validar_cliente_habilitado(cliente)\n",
            "get(pk=pedido.cliente_id)\n",
        ),
        Mutacion(
            "RN-05: los ítems sin cambios toman el precio vigente",
            "cambiados = [item for item in items if _cambia(item, actuales)]",
            "cambiados = list(items)",
        ),
        Mutacion(
            "RN-05 y RN-09: cambiar la cantidad cuenta como sin cambios",
            ' or actual.cantidad != item["cantidad"]',
            "",
        ),
        Mutacion(
            "RN-06: exige stock para la cantidad total, no la diferencia",
            "_validar_stock(items, productos, reservado)",
            "_validar_stock(items, productos)",
        ),
        Mutacion(
            "RN-06: no ajusta el stock al modificar",
            "    _ajustar_stock(productos, diferencias)\n",
            "",
        ),
        Mutacion(
            "RN-06: no bloquea los productos que se sacan",
            '_bloquear_productos(set(actuales) | {item["producto"] for item in items})',
            '_bloquear_productos({item["producto"] for item in items})',
        ),
        Mutacion(
            "RN-01: no exige el mínimo al modificar",
            "    _validar_minimo(pedido.zona, total)\n",
            "",
        ),
        Mutacion(
            "RN-01: usa la zona actual del cliente y no la del pedido",
            "_validar_minimo(pedido.zona, total)",
            "_validar_minimo(cliente.zona, total)",
        ),
        Mutacion(
            "No registra la modificación",
            "    ModificacionPedido.objects.create(",
            "    dict(",
        ),
        Mutacion(
            "Registra una modificación aunque nada cambie",
            "if not any(diferencias.values()):\n        return pedido",
            "if False:\n        return pedido",
        ),
        Mutacion(
            "RN-10: cancelar no valida la transición",
            "    _validar_transicion(pedido, EstadoPedido.CANCELADO)\n",
            "",
        ),
        Mutacion(
            "RN-06: cancelar no devuelve el stock",
            "(EstadoPedido.NO_ENTREGADO, EstadoPedido.CANCELADO)",
            "(EstadoPedido.NO_ENTREGADO,)",
        ),
        Mutacion(
            "RN-11: cualquiera cancela después del corte",
            'if _por_que_no_se_modifica(pedido, momento, "cancelar"):\n',
            "if False:\n",
        ),
        Mutacion(
            "RN-11: el operador cancela después del corte",
            "if usuario.rol != Rol.ADMIN:",
            "if usuario.rol not in ROLES_QUE_CAMBIAN_ESTADO:",
        ),
        Mutacion(
            "RN-11: el motivo no es obligatorio",
            "    if not motivo:\n",
            "    if False:\n",
        ),
        Mutacion(
            "puede_cancelar: el operador también después del corte",
            "return usuario.rol == Rol.ADMIN",
            "return usuario.rol != Rol.CLIENTE",
        ),
        Mutacion(
            "puede_cancelar: no mira TRANSICIONES",
            "if EstadoPedido.CANCELADO not in _permitidos(pedido.estado):\n        return False",
            "if False:\n        return False",
        ),
    ],
)

FECHAS = Grupo(
    archivo="apps/pedidos/fechas.py",
    tests="apps/pedidos/tests/test_fechas.py",
    mutaciones=[
        Mutacion(
            "El instante exacto del corte llega (`<` cambiado por `<=`)",
            "dias and local < corte_de",
            "dias and local <= corte_de",
        ),
        Mutacion(
            "`llega_al_corte` con `<=`",
            "return _en_cordoba(momento) < corte_de",
            "return _en_cordoba(momento) <= corte_de",
        ),
        Mutacion(
            "No convierte el momento a hora de Córdoba",
            "    local = _en_cordoba(momento)\n",
            "    local = momento\n",
        ),
        Mutacion(
            "Zona horaria UTC en vez de Córdoba",
            'ZoneInfo("America/Argentina/Cordoba")',
            'ZoneInfo("UTC")',
        ),
        Mutacion(
            "El corte es el mismo día del reparto (no el anterior)",
            "fecha_entrega - timedelta(days=1)",
            "fecha_entrega - timedelta(days=0)",
        ),
        Mutacion(
            "El corte es dos días antes",
            "fecha_entrega - timedelta(days=1)",
            "fecha_entrega - timedelta(days=2)",
        ),
        Mutacion(
            "Busca repartos solo en los próximos 7 días (no 8)",
            "range(1, 9)",
            "range(1, 8)",
        ),
        Mutacion(
            "Ignora los días de reparto de la zona",
            "if candidata.weekday() in dias and local",
            "if local",
        ),
        Mutacion(
            "Sin chequeo de zona sin días",
            "    if not dias:\n        raise ConflictoError(",
            "    if False:\n        raise ConflictoError(",
        ),
        Mutacion(
            "Acepta momentos sin zona horaria",
            "if momento.tzinfo is None or momento.utcoffset() is None:",
            "if False:",
        ),
        # El corte de un reparto de hoy fue ayer: siempre pasó, así que hoy nunca se elige.
        Mutacion(
            "Busca repartos desde el mismo día (no desde mañana)",
            "range(1, 9)",
            "range(0, 9)",
            equivalente=True,
        ),
    ],
)

PANEL = Grupo(
    archivo="apps/pedidos/selectors.py",
    tests="apps/pedidos/tests/test_panel.py",
    mutaciones=[
        Mutacion(
            "Indicadores: cuentan los cancelados",
            "ESTADOS_QUE_NO_SE_PREPARAN = (EstadoPedido.CANCELADO, EstadoPedido.NO_ENTREGADO)",
            "ESTADOS_QUE_NO_SE_PREPARAN = (EstadoPedido.NO_ENTREGADO,)",
        ),
        Mutacion(
            "Indicadores: cuentan los no entregados",
            "ESTADOS_QUE_NO_SE_PREPARAN = (EstadoPedido.CANCELADO, EstadoPedido.NO_ENTREGADO)",
            "ESTADOS_QUE_NO_SE_PREPARAN = (EstadoPedido.CANCELADO,)",
        ),
        Mutacion(
            "Indicadores: ignoran el filtro de estado",
            "    if estado:\n        a_preparar &= Q(estado=estado)",
            "    if False:\n        a_preparar &= Q(estado=estado)",
        ),
        Mutacion(
            "Por estado: aplica el filtro de estado",
            'Count("pk", filter=Q(estado=valor))',
            'Count("pk", filter=Q(estado=valor) & a_preparar)',
        ),
        Mutacion(
            "Bultos: cuenta ítems en vez de sumar cantidades",
            '.annotate(bultos=Sum("cantidad"))\n        .values("bultos")',
            '.annotate(bultos=Count("cantidad"))\n        .values("bultos")',
        ),
        Mutacion(
            "Bultos: sin el filtro de estados",
            'Sum("bultos_del_pedido", filter=a_preparar)',
            'Sum("bultos_del_pedido")',
        ),
        Mutacion(
            "Monto: sin el filtro de estados",
            'Sum("total", filter=a_preparar)',
            'Sum("total")',
        ),
        Mutacion(
            "Monto: null en vez de 0 sin pedidos",
            'Value(Decimal("0.00")),\n            output_field',
            "Value(None),\n            output_field",
        ),
        Mutacion(
            "Fecha: trae también las fechas posteriores",
            "fecha_desde=fecha, fecha_hasta=fecha, zona_id=zona_id",
            "fecha_desde=fecha, fecha_hasta=None, zona_id=zona_id",
        ),
        Mutacion(
            "Zona: los indicadores ignoran la zona",
            "    if zona_id is not None:\n        pedidos = pedidos.filter(zona_id=zona_id)",
            "    if False:\n        pedidos = pedidos.filter(zona_id=zona_id)",
        ),
        Mutacion(
            "Sin pedido: trae comercios inactivos",
            "Cliente.objects.filter(activo=True, zona__dias_reparto",
            "Cliente.objects.filter(zona__dias_reparto",
        ),
        Mutacion(
            "Sin pedido: ignora los días de reparto de la zona",
            "activo=True, zona__dias_reparto__contains=[fecha.weekday()]",
            "activo=True",
        ),
        Mutacion(
            "Sin pedido: un pedido cancelado cuenta como que pidió",
            "fecha_entrega=fecha).exclude(\n        estado=EstadoPedido.CANCELADO\n    )",
            "fecha_entrega=fecha)",
        ),
        Mutacion(
            "Sin pedido: un pedido de cualquier fecha cuenta",
            'Pedido.objects.filter(cliente=OuterRef("pk"), fecha_entrega=fecha)',
            'Pedido.objects.filter(cliente=OuterRef("pk"))',
        ),
        Mutacion(
            "Sin pedido: ignora la zona",
            "    if zona_id is not None:\n        clientes = clientes.filter(zona_id=zona_id)",
            "    if False:\n        clientes = clientes.filter(zona_id=zona_id)",
        ),
        Mutacion(
            "Sin pedido: sin orden por nombre",
            '.order_by("nombre_fantasia", "id")',
            '.order_by("-id")',
        ),
        Mutacion(
            "Fecha por defecto: también las zonas inactivas",
            "else Zona.objects.filter(activo=True)",
            "else Zona.objects.all()",
        ),
        Mutacion(
            "Fecha por defecto: ignora la zona elegida",
            "Zona.objects.filter(pk=zona_id) if zona_id is not None else",
            "Zona.objects.filter(pk=zona_id) if False else",
        ),
        Mutacion(
            "Fecha por defecto: sin días de reparto da None",
            "return proximo_reparto(dias, hoy) or hoy",
            "return proximo_reparto(dias, hoy)",
        ),
        Mutacion(
            "Próximo reparto: no incluye hoy",
            "    for dias_despues in range(7):",
            "    for dias_despues in range(1, 8):",
            archivo="apps/pedidos/fechas.py",
        ),
        Mutacion(
            "Próximo reparto: busca solo 6 días",
            "    for dias_despues in range(7):",
            "    for dias_despues in range(6):",
            archivo="apps/pedidos/fechas.py",
        ),
        Mutacion(
            "Hoy en UTC y no en hora de Córdoba",
            "    return _en_cordoba(momento).date()",
            "    return momento.date()",
            archivo="apps/pedidos/fechas.py",
        ),
    ],
)

CONSOLIDADO = Grupo(
    archivo="apps/pedidos/selectors.py",
    tests="apps/pedidos/tests/test_consolidado.py",
    mutaciones=[
        Mutacion(
            "RN-13: cuenta los despachados",
            "ESTADOS_DEL_CONSOLIDADO = (EstadoPedido.CONFIRMADO, EstadoPedido.EN_PREPARACION)",
            "ESTADOS_DEL_CONSOLIDADO = (\n    EstadoPedido.CONFIRMADO,\n"
            "    EstadoPedido.EN_PREPARACION,\n    EstadoPedido.DESPACHADO,\n)",
        ),
        Mutacion(
            "RN-13: deja afuera EN_PREPARACION",
            "ESTADOS_DEL_CONSOLIDADO = (EstadoPedido.CONFIRMADO, EstadoPedido.EN_PREPARACION)",
            "ESTADOS_DEL_CONSOLIDADO = (EstadoPedido.CONFIRMADO,)",
        ),
        Mutacion(
            "RN-13: cuenta todos los estados",
            "Pedido.objects.filter(estado__in=ESTADOS_DEL_CONSOLIDADO)",
            "Pedido.objects.all()",
        ),
        Mutacion(
            "RN-13: trae también las fechas posteriores",
            "        fecha_hasta=fecha,\n        zona_id=zona_id,\n    )\n    incluido",
            "        fecha_hasta=None,\n        zona_id=zona_id,\n    )\n    incluido",
        ),
        # Las filas y los totales se agrupan por la zona de cada pedido y las hojas se
        # filtran por zona: el filtro de zona de los pedidos solo achica la consulta.
        Mutacion(
            "RN-13: los pedidos no se filtran por zona",
            "    if zona_id is not None:\n        pedidos = pedidos.filter(zona_id=zona_id)",
            "    if False:\n        pedidos = pedidos.filter(zona_id=zona_id)",
            equivalente=True,
        ),
        Mutacion(
            "Con zona: ignora la zona elegida",
            "zonas.filter(pk=zona_id) if zona_id is not None",
            "zonas.filter(pk=zona_id) if False",
        ),
        Mutacion(
            "Sin zona: trae también las zonas sin pedidos",
            "else zonas.filter(cantidad_pedidos__gt=0)",
            "else zonas",
        ),
        Mutacion(
            "Hojas sin orden por nombre de zona",
            '.order_by("nombre", "id")',
            '.order_by("-id")',
        ),
        Mutacion(
            "Cada hoja trae las filas de todas las zonas",
            "filas=filas_por_zona.get(zona.pk, [])",
            "filas=[fila for lista in filas_por_zona.values() for fila in lista]",
        ),
        Mutacion(
            "Cantidad de pedidos sin distinct (cuenta ítems)",
            'Count("pedidos", filter=incluido, distinct=True)',
            'Count("pedidos", filter=incluido)',
        ),
        Mutacion(
            "Total de bultos cuenta los pedidos excluidos",
            'Sum("pedidos__items__cantidad", filter=incluido)',
            'Sum("pedidos__items__cantidad")',
        ),
        Mutacion(
            "Filas: cuentan ítems en vez de sumar cantidades",
            '.annotate(bultos=Sum("cantidad"))\n        .order_by(',
            '.annotate(bultos=Count("cantidad"))\n        .order_by(',
        ),
        Mutacion(
            "Filas: sin orden por categoría",
            '.order_by("producto__categoria__nombre", "producto__nombre", "producto")',
            '.order_by("producto__nombre", "producto")',
        ),
        Mutacion(
            "Total general: solo la primera hoja",
            "total_bultos=sum(hoja.total_bultos for hoja in hojas)",
            "total_bultos=hojas[0].total_bultos if hojas else 0",
        ),
    ],
)

GRUPOS = {
    "servicios": SERVICIOS,
    "estados": ESTADOS,
    "modificacion": MODIFICACION,
    "fechas": FECHAS,
    "panel": PANEL,
    "consolidado": CONSOLIDADO,
}


# --- Ejecución ---------------------------------------------------------------

TIMEOUT_PYTEST = 900  # segundos por corrida de pytest
WORKERS_POR_DEFECTO = 2  # medido: 2 es lo más rápido en 4 núcleos; con 3 o 4 compiten con Postgres
NO_SE_COPIA = shutil.ignore_patterns(
    ".venv", "__pycache__", ".pytest_cache", ".ruff_cache", ".env", "*.orig", "scripts"
)
PRIMER_FALLO = re.compile(r"^(?:FAILED|ERROR) (\S+)", re.MULTILINE)


@dataclass(frozen=True)
class Tarea:
    grupo: str
    mutacion: Mutacion | None  # None: la corrida de control, sin mutar


class ControlFallido(Exception):
    """Un test falla sin mutaciones: los resultados de la corrida no sirven."""

    def __init__(self, resultado: "Resultado") -> None:
        super().__init__(f"{resultado.tarea.grupo}: {resultado.primer_test}")


@dataclass
class Resultado:
    tarea: Tarea
    primer_test: str | None  # el primer test que falla; None si pasan todos
    segundos: float
    repetida: bool = False  # sobrevivió en paralelo y se repitió sola


class Postgres:
    """Crea, clona y borra las bases de tests de los workers."""

    def __init__(self) -> None:
        import environ  # del entorno virtual del backend

        env = environ.Env()
        environ.Env.read_env(BACKEND / ".env")
        self.url = env.str("DATABASE_URL")
        self.datos = env.db_url("DATABASE_URL")
        self.plantilla = f"test_{self.datos['NAME']}_mut_plantilla"
        self.clonando = threading.Lock()  # un CREATE DATABASE por vez sobre la plantilla

    def url_con_base(self, nombre: str) -> str:
        from urllib.parse import urlsplit

        return urlsplit(self.url)._replace(path=f"/{nombre}").geturl()

    def nombre_worker(self, numero: int) -> str:
        """Nombre de la base del worker. Django le antepone `test_` para la de tests."""
        return f"{self.datos['NAME']}_mut{numero}"

    def ejecutar(self, *sentencias) -> None:
        import psycopg

        with psycopg.connect(
            host=self.datos["HOST"],
            port=self.datos["PORT"] or None,
            user=self.datos["USER"],
            password=self.datos["PASSWORD"],
            dbname="postgres",
            autocommit=True,
        ) as conexion:
            for sentencia in sentencias:
                conexion.execute(sentencia)

    def borrar(self, nombre: str) -> None:
        from psycopg import sql

        self.ejecutar(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(nombre)))

    def crear_plantilla(self, copia: Path) -> None:
        """Crea la plantilla y le aplica las migraciones, una sola vez por corrida."""
        from psycopg import sql

        self.borrar(self.plantilla)
        self.ejecutar(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.plantilla)))
        resultado = subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"],
            cwd=copia,
            env=entorno(self.url_con_base(self.plantilla)),
            capture_output=True,
            text=True,
            timeout=TIMEOUT_PYTEST,
        )
        if resultado.returncode:
            raise RuntimeError(f"No se pudo migrar la plantilla:\n{resultado.stderr}")

    def clonar_plantilla(self, numero: int) -> None:
        from psycopg import sql

        base = sql.Identifier(f"test_{self.nombre_worker(numero)}")
        with self.clonando:
            self.ejecutar(
                sql.SQL("DROP DATABASE IF EXISTS {}").format(base),
                sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(
                    base, sql.Identifier(self.plantilla)
                ),
            )


def entorno(url_base: str) -> dict[str, str]:
    """Variables para los procesos hijos: su propia base y sin `.pyc`.

    Sin `.pyc`, Python siempre compila el archivo mutado: si la mutación no cambia el
    tamaño y se escribe en el mismo segundo, podría usar el `.pyc` de la versión anterior.
    """
    return {
        **os.environ,
        "DATABASE_URL": url_base,
        "DJANGO_SETTINGS_MODULE": "config.settings.test",
        "PYTHONDONTWRITEBYTECODE": "1",
    }


@dataclass
class Worker:
    numero: int
    copia: Path
    postgres: Postgres
    proceso: subprocess.Popen | None = field(default=None, repr=False)

    def correr(self, tarea: Tarea) -> Resultado:
        """Aplica la mutación en su copia, corre los tests y restaura el archivo."""
        grupo = GRUPOS[tarea.grupo]
        archivo = self.copia / grupo.archivo_de(tarea.mutacion) if tarea.mutacion else None
        if archivo is None:
            return self._control(tarea, grupo)
        original = archivo.read_text()
        inicio = time.monotonic()
        try:
            archivo.write_text(original.replace(tarea.mutacion.original, tarea.mutacion.mutado))
            primer_test = self._pytest(grupo.tests)
        finally:
            archivo.write_text(original)
        return Resultado(tarea, primer_test, time.monotonic() - inicio)

    def _control(self, tarea: Tarea, grupo: Grupo) -> Resultado:
        """Corre los tests del grupo sin mutar nada."""
        inicio = time.monotonic()
        return Resultado(tarea, self._pytest(grupo.tests), time.monotonic() - inicio)

    def _pytest(self, tests: str) -> str | None:
        self.postgres.clonar_plantilla(self.numero)
        self.proceso = subprocess.Popen(
            [sys.executable, "-m", "pytest", tests, "-x", "-q", "-p", "no:cacheprovider"]
            + ["--reuse-db"],
            cwd=self.copia,
            env=entorno(self.postgres.url_con_base(self.postgres.nombre_worker(self.numero))),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        try:
            salida, _ = self.proceso.communicate(timeout=TIMEOUT_PYTEST)
        except subprocess.TimeoutExpired:
            self.proceso.kill()
            return f"(se cortó a los {TIMEOUT_PYTEST} s)"
        if self.proceso.returncode == 0:
            return None
        fallo = PRIMER_FALLO.search(salida)
        if fallo:
            return fallo.group(1)
        ultima = salida.strip().splitlines()[-1:] or ["sin salida"]
        return f"(pytest terminó con código {self.proceso.returncode}: {ultima[0]})"

    def cortar(self) -> None:
        if self.proceso and self.proceso.poll() is None:
            self.proceso.kill()


def correr_en_paralelo(workers: list[Worker], tareas: list[Tarea]) -> list[Resultado]:
    """Reparte las tareas entre los workers. Cada worker corre una tarea por vez."""
    cola: queue.Queue[Tarea] = queue.Queue()
    for tarea in tareas:
        cola.put(tarea)
    resultados: list[Resultado] = []
    errores: list[BaseException] = []
    total = len(tareas)

    def trabajar(worker: Worker) -> None:
        while not errores:
            try:
                tarea = cola.get_nowait()
            except queue.Empty:
                return
            try:
                resultado = worker.correr(tarea)
            except BaseException as error:  # noqa: BLE001 - se informa en el hilo principal
                errores.append(error)
                return
            if resultado.tarea.mutacion is None and resultado.primer_test:
                errores.append(ControlFallido(resultado))
                return
            resultados.append(resultado)
            informar_avance(len(resultados), total, resultado)

    hilos = [threading.Thread(target=trabajar, args=(w,), daemon=True) for w in workers]
    for hilo in hilos:
        hilo.start()
    try:
        while any(hilo.is_alive() for hilo in hilos):
            for hilo in hilos:
                hilo.join(timeout=0.5)
    except KeyboardInterrupt:
        errores.append(KeyboardInterrupt())
        for worker in workers:
            worker.cortar()
        for hilo in hilos:
            hilo.join()
        raise
    if errores:
        raise errores[0]
    return resultados


def informar_avance(hechas: int, total: int, resultado: Resultado) -> None:
    tarea = resultado.tarea
    nombre = tarea.mutacion.nombre if tarea.mutacion else "control, sin mutar"
    estado = resultado.primer_test or "ningún test falla"
    print(
        f"[{hechas}/{total}] {tarea.grupo} · {nombre} → {estado} ({resultado.segundos:.0f} s)",
        file=sys.stderr,
        flush=True,
    )


@contextmanager
def preparar_workers(cantidad: int) -> Iterator[list[Worker]]:
    """Copia el backend para cada worker y arma la plantilla; al salir borra todo."""
    postgres = Postgres()
    directorio = Path(tempfile.mkdtemp(prefix="mutaciones-"))
    workers = []
    try:
        for numero in range(1, cantidad + 1):
            copia = directorio / f"worker{numero}"
            shutil.copytree(BACKEND, copia, ignore=NO_SE_COPIA)
            if (BACKEND / ".env").exists():
                (copia / ".env").symlink_to(BACKEND / ".env")
            workers.append(Worker(numero, copia, postgres))
        postgres.crear_plantilla(workers[0].copia)
        yield workers
    finally:
        for worker in workers:
            worker.cortar()
        shutil.rmtree(directorio, ignore_errors=True)
        for worker in workers:
            postgres.borrar(f"test_{postgres.nombre_worker(worker.numero)}")
        postgres.borrar(postgres.plantilla)


# --- Selección, chequeos y tablas ---------------------------------------------


def elegir(grupos: list[str], textos: list[str]) -> dict[str, list[Mutacion]]:
    """Las mutaciones a correr por grupo: de los grupos pedidos y, con -m, por nombre."""
    elegidas = {}
    for nombre in grupos or GRUPOS:
        mutaciones = [
            mutacion
            for mutacion in GRUPOS[nombre].mutaciones
            if not textos or any(t.casefold() in mutacion.nombre.casefold() for t in textos)
        ]
        if mutaciones:
            elegidas[nombre] = mutaciones
    if not elegidas:
        sys.exit("Ninguna mutación coincide con lo pedido. Mirá los nombres con --listar.")
    return elegidas


def chequear_fragmentos(elegidas: dict[str, list[Mutacion]]) -> None:
    for nombre, mutaciones in elegidas.items():
        grupo = GRUPOS[nombre]
        for relativo in grupo.archivos():
            archivo = BACKEND / relativo
            copia_vieja = archivo.with_name(archivo.name + ".orig")
            if copia_vieja.exists():
                sys.exit(
                    f"Existe {copia_vieja}, de una corrida interrumpida de una versión anterior "
                    f"del script. Revisá {archivo} con git diff, restauralo y borrá la copia."
                )
        for mutacion in mutaciones:
            archivo = BACKEND / grupo.archivo_de(mutacion)
            if archivo.read_text().count(mutacion.original) != 1:
                sys.exit(f"«{mutacion.nombre}»: el fragmento no aparece una sola vez en {archivo}.")


def controles(elegidas: dict[str, list[Mutacion]]) -> list[Tarea]:
    """Las corridas sin mutar que hacen falta: una por grupo, salvo que sus tests ya estén
    dentro de los de otro grupo elegido (los de `estados` están dentro de `apps/pedidos`)."""
    tareas = []
    for nombre in elegidas:
        tests = GRUPOS[nombre].tests
        cubierto = any(
            otro != nombre and tests.startswith(GRUPOS[otro].tests.rstrip("/") + "/")
            for otro in elegidas
        )
        if not cubierto:
            tareas.append(Tarea(nombre, None))
    return tareas


def huellas(elegidas: dict[str, list[Mutacion]]) -> dict[str, str]:
    archivos = {archivo for nombre in elegidas for archivo in GRUPOS[nombre].archivos()}
    return {a: hashlib.sha256((BACKEND / a).read_bytes()).hexdigest() for a in sorted(archivos)}


def imprimir_tablas(elegidas: dict[str, list[Mutacion]], resultados: list[Resultado]) -> None:
    por_tarea = {(r.tarea.grupo, r.tarea.mutacion): r for r in resultados}
    for nombre, mutaciones in elegidas.items():
        grupo = GRUPOS[nombre]
        archivos = " y ".join(f"`{archivo}`" for archivo in grupo.archivos())
        print(f"\n### {nombre}: {archivos}, contra `{grupo.tests}`\n")
        print("| Mutación | Detectada | Primer test que la detecta |")
        print("| --- | --- | --- |")
        for mutacion in mutaciones:
            resultado = por_tarea[(nombre, mutacion)]
            test = resultado.primer_test
            if test is None:
                detectada = "No (equivalente)" if mutacion.equivalente else "**No**"
            elif mutacion.equivalente:
                detectada = "Sí, aunque está marcada como equivalente: revisala"
            else:
                detectada = "Sí, al repetirla sola" if resultado.repetida else "Sí"
            celda = f"`{test.rsplit('/', 1)[-1]}`" if test and not test.startswith("(") else test
            print(f"| {mutacion.nombre} | {detectada} | {celda or '—'} |")


def formatear(segundos: float) -> str:
    minutos, resto = divmod(round(segundos), 60)
    return f"{minutos} min {resto} s" if minutos else f"{resto} s"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "grupos", nargs="*", help=f"grupos: {', '.join(GRUPOS)} (todos si no se indica)"
    )
    parser.add_argument(
        "-m",
        "--mutacion",
        action="append",
        default=[],
        metavar="TEXTO",
        help="solo las mutaciones cuyo nombre contiene TEXTO (se puede repetir)",
    )
    parser.add_argument(
        "-j",
        "--workers",
        type=int,
        default=WORKERS_POR_DEFECTO,
        help=f"mutaciones en paralelo (por defecto {WORKERS_POR_DEFECTO})",
    )
    parser.add_argument("--listar", action="store_true", help="muestra grupos y mutaciones")
    args = parser.parse_args()
    desconocidos = [nombre for nombre in args.grupos if nombre not in GRUPOS]
    if desconocidos:
        parser.error(f"grupos desconocidos: {', '.join(desconocidos)}")

    elegidas = elegir(args.grupos, args.mutacion)
    if args.listar:
        for nombre, mutaciones in elegidas.items():
            grupo = GRUPOS[nombre]
            print(f"{nombre} ({' y '.join(grupo.archivos())}, contra {grupo.tests}):")
            for mutacion in mutaciones:
                print(f"  - {mutacion.nombre}{' (equivalente)' if mutacion.equivalente else ''}")
        return
    chequear_fragmentos(elegidas)
    antes = huellas(elegidas)
    inicio = time.monotonic()

    # Primero los controles (sin mutar) y después las mutaciones de los grupos que corren
    # una app entera, que son las más lentas: así ningún worker se queda con una larga al
    # final. Los controles corren a la par de las primeras mutaciones; si uno falla, se
    # corta todo.
    mutaciones = [Tarea(nombre, m) for nombre, lista in elegidas.items() for m in lista]
    mutaciones.sort(key=lambda tarea: GRUPOS[tarea.grupo].tests.endswith(".py"))
    tareas = controles(elegidas) + mutaciones
    cantidad = max(1, min(args.workers, len(tareas)))
    with preparar_workers(cantidad) as workers:
        print(f"Plantilla migrada; {cantidad} workers.", file=sys.stderr, flush=True)
        try:
            resultados = correr_en_paralelo(workers, tareas)
        except ControlFallido as error:
            sys.exit(f"Los tests fallan sin mutaciones ({error}): arreglalos primero.")
        resultados = [r for r in resultados if r.tarea.mutacion is not None]

        dudosas = [
            r for r in resultados if r.primer_test is None and not r.tarea.mutacion.equivalente
        ]
        if dudosas and cantidad > 1:
            print(f"Repito solas {len(dudosas)} que sobrevivieron.", file=sys.stderr, flush=True)
            for resultado in dudosas:
                repetido = correr_en_paralelo(workers[:1], [resultado.tarea])[0]
                resultado.primer_test, resultado.repetida = repetido.primer_test, True

    if huellas(elegidas) != antes:
        sys.exit("¡Cambió un archivo del repo durante la corrida! Revisalo con git diff.")
    imprimir_tablas(elegidas, resultados)
    print(f"\nTiempo total: {formatear(time.monotonic() - inicio)} con {cantidad} workers.")

    sobrevivientes = [
        r.tarea.mutacion
        for r in resultados
        if r.primer_test is None and not r.tarea.mutacion.equivalente
    ]
    if sobrevivientes:
        print("\nMutaciones que no detecta ningún test:")
        for mutacion in sobrevivientes:
            print(f"- {mutacion.nombre}")
        sys.exit(1)
    print("\nTodas las mutaciones no equivalentes hacen fallar al menos un test.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(
            "\nCortado. Los archivos del repo no se tocan; las copias y las bases de los "
            "workers ya se borraron."
        )
