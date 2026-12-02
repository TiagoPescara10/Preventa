"""Pruebas de mutación de pedidos: comprueba que los tests detectan errores reales.

Para cada mutación reemplaza un fragmento del código por una versión con un error, corre
los tests, cuenta cuántos fallan y restaura el archivo original. Una mutación que no hace
fallar ningún test indica un hueco en las pruebas (salvo las marcadas como equivalentes,
que no cambian el comportamiento).

Uso, desde backend/ y con la base de tests disponible (Postgres en el puerto 5433):

    .venv/bin/python scripts/mutaciones.py              # todos los grupos
    .venv/bin/python scripts/mutaciones.py servicios    # crear_pedido (~15 minutos)
    .venv/bin/python scripts/mutaciones.py estados      # cambio de estado (~10 minutos)
    .venv/bin/python scripts/mutaciones.py fechas       # fecha de entrega (~10 segundos)

Imprime una tabla en Markdown (la de docs/pruebas.md) y termina con código 1 si alguna
mutación no equivalente sobrevive.

**Seguridad.** Antes de mutar guarda una copia `<archivo>.orig` y la restaura al terminar,
también con Ctrl+C. Si encuentra una copia de una corrida interrumpida, no arranca: revisá
el archivo con `git diff` y restauralo antes de volver a correr.
"""

import argparse
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Mutacion:
    nombre: str
    original: str  # fragmento del código que se reemplaza (tiene que aparecer una sola vez)
    mutado: str
    equivalente: bool = False  # no cambia el comportamiento: ningún test puede detectarla


@dataclass(frozen=True)
class Grupo:
    archivo: str  # relativo a backend/
    tests: str  # lo que se le pasa a pytest
    mutaciones: list[Mutacion]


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
            "fecha_entrega = calcular_fecha_entrega(cliente.zona, momento)",
            "fecha_entrega = momento.date()",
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
            "lista=cliente.lista_precios, producto_id__in=productos",
            "producto_id__in=productos",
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
            'Decimal("0.00"))\n    _validar_minimo',
            'Decimal("1.00"))\n    _validar_minimo',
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
            '.filter(pk__in=ids_pedidos)\n        .order_by("pk")',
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
            "if nuevo_estado == EstadoPedido.NO_ENTREGADO:",
            "if True:",
        ),
        Mutacion(
            "RN-06: devuelve el stock de todos los pedidos",
            "ItemPedido.objects.filter(pedido__in=pedidos)",
            "ItemPedido.objects.all()",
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
            "    if not dias:\n",
            "    if False:\n",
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

GRUPOS = {"servicios": SERVICIOS, "estados": ESTADOS, "fechas": FECHAS}


def correr_tests(tests: str) -> tuple[int, str]:
    """Corre pytest y devuelve (tests que fallan, línea de resumen)."""
    resultado = subprocess.run(
        [sys.executable, "-m", "pytest", tests, "-q", "-p", "no:cacheprovider"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=900,
    )
    lineas = resultado.stdout.strip().splitlines()
    resumen = lineas[-1] if lineas else resultado.stderr.strip()
    fallan = re.search(r"(\d+) failed", resumen)
    errores = re.search(r"(\d+) errors?", resumen)
    return int(fallan.group(1) if fallan else 0) + int(errores.group(1) if errores else 0), resumen


def correr_grupo(nombre: str, grupo: Grupo) -> list[Mutacion]:
    """Aplica cada mutación del grupo. Devuelve las no equivalentes que sobrevivieron."""
    archivo = BACKEND / grupo.archivo
    copia = archivo.with_name(archivo.name + ".orig")
    if copia.exists():
        sys.exit(
            f"Existe {copia}: una corrida anterior se interrumpió. Revisá {archivo} con "
            "git diff, restauralo y borrá la copia antes de volver a correr."
        )
    original = archivo.read_text()
    for mutacion in grupo.mutaciones:
        if original.count(mutacion.original) != 1:
            sys.exit(f"«{mutacion.nombre}»: el fragmento no aparece una sola vez en {archivo}.")

    ok, resumen = correr_tests(grupo.tests)
    if ok:
        sys.exit(f"Los tests fallan sin mutaciones ({resumen}): arreglalos primero.")

    print(f"\n### {nombre}: `{grupo.archivo}`, contra `{grupo.tests}`\n")
    print("| Mutación | Tests que fallan |")
    print("| --- | --- |")
    sobrevivientes = []
    shutil.copy2(archivo, copia)
    try:
        for mutacion in grupo.mutaciones:
            archivo.write_text(original.replace(mutacion.original, mutacion.mutado))
            fallan, _ = correr_tests(grupo.tests)
            nota = " (equivalente)" if mutacion.equivalente else ""
            print(f"| {mutacion.nombre} | {fallan}{nota} |", flush=True)
            if fallan == 0 and not mutacion.equivalente:
                sobrevivientes.append(mutacion)
    finally:
        archivo.write_text(original)
        copia.unlink()
    return sobrevivientes


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "grupo", nargs="?", choices=[*GRUPOS, "todas"], default="todas", help="qué mutar"
    )
    args = parser.parse_args()
    elegidos = GRUPOS if args.grupo == "todas" else {args.grupo: GRUPOS[args.grupo]}

    sobrevivientes = []
    for nombre, grupo in elegidos.items():
        sobrevivientes += correr_grupo(nombre, grupo)

    if sobrevivientes:
        print("\nMutaciones que no detecta ningún test:")
        for mutacion in sobrevivientes:
            print(f"- {mutacion.nombre}")
        sys.exit(1)
    print("\nTodas las mutaciones no equivalentes hacen fallar al menos un test.")


if __name__ == "__main__":
    main()
