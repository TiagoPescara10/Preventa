# Estrategia de pruebas

Cómo se prueban las reglas de negocio de pedidos (HU-09): qué casos se eligieron y por qué, cómo se prueba la concurrencia y cómo se comprobó que los tests detectan errores (pruebas de mutación). Cubre `apps/pedidos/fechas.py` (RN-02) y `apps/pedidos/services.py` (`crear_pedido`, el cambio de estado de HU-13 y la modificación y cancelación de HU-12 y HU-14) el panel de pedidos del día de HU-15 y el consolidado de armado de HU-16 (RN-13), los dos en `selectors.py`.

## Cómo se corren

```bash
cd backend
.venv/bin/python -m pytest                      # todo el backend
.venv/bin/python -m pytest apps/pedidos         # solo pedidos
.venv/bin/python -m pytest -k rn06              # los tests de una regla
```

Los tests usan PostgreSQL (puerto 5433 en desarrollo): los bloqueos `select_for_update` y las restricciones condicionales no se pueden probar con SQLite.

## Organización

| Archivo | Qué prueba | Tests |
| --- | --- | --- |
| `tests/test_fechas.py` | Fecha de entrega y corte (RN-02). Funciones puras, sin base | 59 |
| `tests/test_crear_pedido.py` | El servicio `crear_pedido`: una sección por regla, orden de las reglas, atomicidad y concurrencia | 65 |
| `tests/test_cambiar_estado.py` | `cambiar_estado` y `cambiar_estado_masivo` (RN-10 y devolución de stock de RN-06): cada transición válida e inválida, permisos, masivo todo o nada, concurrencia y los endpoints `/estado/` y `/estado-masivo/` | 77 |
| `tests/test_modificar_cancelar.py` | `modificar_pedido` y `cancelar_pedido`: RN-03 y RN-11 por rol y alrededor del corte, lo que se reaplica de crear (RN-01, RN-05, RN-06, RN-07, RN-08, RN-09), atomicidad, concurrencia, que `puede_modificar` y `puede_cancelar` del detalle digan lo mismo que los servicios, y los endpoints `/items/` y `/cancelar/` | 126 |
| `tests/test_panel.py` | Panel del día (HU-15): cada indicador (cantidad, monto, bultos, por estado), cada filtro (fecha, zona, estado), los comercios que no pidieron, la fecha por defecto (próximo reparto, en hora de Córdoba), el endpoint `/panel/`, permisos y cantidad de consultas | 63 |
| `tests/test_consolidado.py` | Consolidado de armado (HU-16, RN-13): suma por producto, estados que entran y que no, otras fechas y zonas, una hoja por zona, orden de las filas por categoría y nombre, consolidado vacío, fecha por defecto, el endpoint `/consolidado/`, permisos y cantidad de consultas | 37 |
| `tests/test_pedido_operador.py` | HU-11: ADMIN y OPERADOR cargan un pedido a nombre de un comercio, con las mismas reglas y respuestas que si lo mandara el comercio | 38 |
| `tests/test_api.py` | `POST /api/v1/pedidos/`: formato de la respuesta, status, código e ítem de cada error, permisos | 19 |
| `tests/test_models.py` | Restricciones de la base (respaldo de RN-04, RN-07, RN-08, RN-10 y RN-14) | 50 |
| `tests/test_services.py` | Numeración correlativa (RN-14), incluida la concurrencia | 5 |
| `tests/test_admin.py` | El admin de Django es de solo lectura | 6 |
| `core/tests/test_matriz_permisos.py` | Cada endpoint × cada rol (incluidas las filas "crear pedido", "avanzar estado", "modificar", "cancelar", "ver panel" y "ver consolidado") | — |

Los tests de reglas se nombran `test_rnXX_...` para encontrarlos por código. Las restricciones de la base se prueban con `.create()` sin `full_clean()`, así lo que se rechaza lo rechaza la base misma y no la validación de Django.

## RN-02 · Particiones de equivalencia y valores límite

Resumen del comentario de `test_fechas.py`. La semana de referencia es la de diciembre de 2026 en hora de Córdoba (UTC-3): lunes 7, martes 8 … domingo 13, lunes 14, martes 15.

### Particiones

| # | Partición | Clases |
| --- | --- | --- |
| 1 | Momento respecto del corte del próximo reparto | Antes del corte → ese reparto · en el corte o después → el siguiente |
| 2 | Día de la semana del momento | Día sin reparto antes de uno de reparto · día de reparto (nunca sale el mismo día) · sábado · domingo · domingo como día de corte (reparto el lunes) |
| 3 | Cantidad de días de reparto de la zona | Uno · varios (martes y viernes) · todos (lunes a sábado) |
| 4 | Hora de corte | Mínimo 00:00 · típica 18:00 · máximo 23:59 |
| 5 | Zona horaria del momento | Córdoba · UTC del mismo día · UTC que en Córdoba todavía es el día anterior · otra zona (Madrid) |
| 6 | Entradas inválidas | Zona sin días de reparto (409 RN-02) · momento sin zona horaria (error de programación) |

### Valores límite

| Límite | Casos |
| --- | --- |
| Alrededor de cada corte | 1 minuto antes · el último microsegundo antes · el instante exacto · 1 minuto después |
| Corte a las 00:00 | Domingo 23:59 llega al martes; lunes 00:00 y 00:01 ya no |
| Corte a las 23:59 | 23:58 llega; 23:59 y 23:59:59 ya no; el martes a las 00:00 tampoco |
| Mayor distancia posible | Zona de un solo día (lunes, corte 00:00) con el corte recién pasado: 8 días |
| Cruce de año | El corte del 1/1/2027 es el 31/12/2026 |

**Decisión sobre el instante exacto.** En el minuto exacto del corte el pedido pasa al reparto siguiente: se llega a tiempo solo si el momento es estrictamente anterior al corte (ver RN-02 en `docs/reglas-de-negocio.md`).

### Propiedades

En lugar de una librería de pruebas por propiedades, se recorren **todos los minutos de una semana** (10.080) para 6 zonas distintas (martes y viernes 18:00, lunes y jueves 18:00, solo miércoles 12:30, solo lunes 00:00, solo sábado 23:59 y todos los días 18:00), alternando momentos en hora de Córdoba y en UTC. Para cada momento se verifica que:

- la fecha calculada es un día de reparto de la zona;
- su corte es posterior al momento;
- nunca es el mismo día del pedido;
- es la más cercana: ningún día de reparto anterior tiene el corte sin pasar.

Recorrer la semana entera es exhaustivo a nivel de minuto y tarda menos de 0,1 segundos por zona.

## Atomicidad

`crear_pedido` corre en una sola transacción. El test `test_ante_cualquier_error_no_queda_nada_guardado_ni_stock_tocado` se repite con 9 errores distintos (RN-09 del cliente y del producto, RN-05, RN-07 por repetido y por cantidad, RN-04, RN-06 en el primer y en el último ítem, y RN-01). En cada caso verifica que:

- no queda pedido, ítems ni historial;
- el stock de todos los productos sigue igual;
- el número no se consumió: el próximo pedido válido es el A-1001.

Otro test simula una falla al guardar el historial (después de reservar el stock y tomar el número) y comprueba que también se revierte todo.

## Concurrencia

Los tests de concurrencia usan `@pytest.mark.django_db(transaction=True)`, así cada hilo trabaja con su propia conexión y sus transacciones se confirman de verdad. Todos los hilos arrancan a la vez con una `threading.Barrier`.

Para que la carrera ocurra siempre, el test pone una segunda barrera (con un tiempo límite de 2 segundos) en el cálculo de la fecha de entrega. Ese cálculo pasa *después* de leer el cliente y el stock y *antes* de reservarlo:

- **Sin los bloqueos:** todas las transacciones llegan a la barrera con el mismo stock leído y siguen juntas, así que la carrera ocurre siempre, aunque la máquina esté cargada.
- **Con los bloqueos:** solo llega a la barrera la transacción que tiene el bloqueo, porque las demás esperan antes. Al vencer el tiempo límite, la barrera se rompe y cada una sigue sin esperar. La segunda transacción lee el stock ya descontado.

Al principio se usaba una demora fija de 0,3 segundos en ese punto. En una corrida de mutaciones, la mutación "sin `select_for_update`" hizo fallar 1 test en lugar de 2: si un hilo arrancaba más de 0,3 segundos tarde, leía el stock cuando el otro ya había confirmado, y el test pasaba sin bloqueos. Con la barrera, las dos mutaciones de bloqueo se detectan siempre, también con todos los núcleos de la máquina al 100%.

| Test | Escenario | Qué se verifica |
| --- | --- | --- |
| `test_rn06_dos_pedidos_simultaneos_por_las_ultimas_unidades` | Quedan 5 bultos; dos comercios piden 3 a la vez | Uno confirma; el otro recibe RN-06 «Solo podés pedir hasta 2 bultos…»; quedan 2 y se reservaron 3 |
| `test_rn06_muchos_pedidos_simultaneos_nunca_dejan_el_stock_negativo` | Quedan 5 bultos; cuatro comercios piden 2 a la vez | Confirman dos y los otros dos reciben RN-06; queda 1; los números son A-1001 y A-1002 |
| `test_rn04_dos_pedidos_simultaneos_del_mismo_cliente_y_fecha` | El mismo comercio confirma dos pedidos a la vez, con productos distintos | Uno confirma y el otro recibe 409 RN-04; hay un solo pedido |
| `test_rn14_no_hay_duplicados_con_creaciones_concurrentes` | 8 transacciones piden número a la vez | Los números son A-1001 … A-1008, sin repetidos ni huecos |
| `test_rn10_dos_operadores_cambian_el_mismo_pedido_a_la_vez` | Dos operadores pasan el mismo pedido a En preparación a la vez | Uno lo cambia; el otro recibe 409 RN-10 «ya está En preparación»; queda un solo cambio en el historial |
| `test_rn06_entregado_y_no_entregado_a_la_vez_devuelven_el_stock_a_lo_sumo_una_vez` | Un pedido despachado se marca Entregado y No entregado a la vez | Gana uno; el stock se devuelve solo si ganó No entregado |
| `test_masivos_simultaneos_con_los_mismos_pedidos_en_orden_inverso` | Dos cambios masivos con los mismos pedidos en orden inverso | Uno cambia los dos; el otro recibe 409 con los dos pedidos y no hay deadlock |
| `test_modificar_y_cancelar_el_mismo_pedido_a_la_vez` | Un cliente sube la yerba de 4 a 10 mientras un operador cancela el pedido | Termina cancelado y vuelve todo el stock: si modificó primero, la cancelación devuelve las cantidades nuevas; si canceló primero, la modificación recibe 409 RN-03 |
| `test_dos_cancelaciones_del_mismo_pedido_a_la_vez_devuelven_el_stock_una_vez` | Cliente y administrador cancelan el mismo pedido a la vez | Uno cancela y el otro recibe 409 RN-10; el stock se devuelve una sola vez |

En modificar y cancelar la barrera va en `llega_al_corte`, que las dos operaciones consultan después de bloquear y leer el pedido y antes de guardar.

En el cambio de estado la barrera va en la validación de la transición (`_no_pueden_cambiar`), que pasa después de bloquear y leer el estado y antes de guardarlo.

En el test de RN-04 los dos pedidos usan productos distintos a propósito. Con el mismo producto, el bloqueo de ese producto ya los pone en fila y el test no detectaba la falta del bloqueo del cliente (lo mostró la primera corrida de mutaciones).

**Orden de los bloqueos.** Toda operación que bloquea filas lo hace en un orden fijo: `crear_pedido` bloquea cliente → productos por id ascendente → contador de números, y el cambio de estado, la modificación y la cancelación bloquean pedidos por id ascendente → productos por id ascendente (al modificar, los viejos y los nuevos; al cancelar o marcar No entregado, los del pedido). Con un orden fijo, dos transacciones nunca se esperan en cruz y no hay deadlocks. `test_masivo_bloquea_los_pedidos_en_orden_de_id` y `test_rn06_bloquea_los_productos_viejos_y_nuevos_en_orden_de_id` verifican que las consultas que bloquean ordenan por id (y que al modificar se bloquean también los productos que se sacan).

## Pruebas de mutación

Para comprobar que los tests detectan errores reales se introdujo a propósito un error por vez en el código ("mutación") y se corrieron los tests. Una mutación se considera detectada si hace fallar al menos un test; las tablas muestran el primero que falla. Un mutante que no hace fallar ningún test indica un hueco en las pruebas. Las mutaciones se eligieron a mano, una por cada regla y cada límite importante.

### Cómo correrlas

El script `backend/scripts/mutaciones.py` aplica cada mutación reemplazando un fragmento del código y corre los tests del grupo con `pytest -x`, que corta en el primer test que falla. Se corre desde `backend/`, con Postgres disponible:

```bash
cd backend
.venv/bin/python scripts/mutaciones.py                  # todos los grupos: unos 7 min
.venv/bin/python scripts/mutaciones.py servicios        # crear_pedido: unos 3 min 50 s
.venv/bin/python scripts/mutaciones.py estados          # cambio de estado: 1 min
.venv/bin/python scripts/mutaciones.py modificacion     # modificar y cancelar: unos 2 min 20 s
.venv/bin/python scripts/mutaciones.py fechas           # fecha de entrega: menos de 1 min
.venv/bin/python scripts/mutaciones.py panel            # panel del día: 1 min
.venv/bin/python scripts/mutaciones.py consolidado      # consolidado de armado: 40 s
.venv/bin/python scripts/mutaciones.py estados fechas   # varios grupos
.venv/bin/python scripts/mutaciones.py -m "RN-11"       # solo las que tienen ese texto en el nombre
.venv/bin/python scripts/mutaciones.py --listar         # grupos y nombres, sin correr nada
.venv/bin/python scripts/mutaciones.py -j 1             # sin paralelismo (por defecto, 2 workers)
```

- **Salida:** imprime en Markdown las tablas de esta sección, listas para pegar acá. El avance de cada mutación sale por la salida de errores.
- **Código de salida:** termina con código 1 si alguna mutación no equivalente no hace fallar ningún test, y lista cuáles son.
- **Tests de cada grupo:** cada grupo corre solo los tests de su app o de su archivo (`apps/pedidos`, `test_cambiar_estado.py`, `test_modificar_cancelar.py`, `test_fechas.py`, `test_panel.py`, `test_consolidado.py`), no toda la suite.
- **Workers:** cada worker trabaja sobre su propia copia del backend en un directorio temporal y con su propia base de tests. Dos workers nunca mutan el mismo archivo, y los tests de concurrencia de uno no ven los datos de otro.
- **Base de tests:** al arrancar se crea una base plantilla y se migra una sola vez. Antes de cada corrida, la base del worker se clona de esa plantilla (`CREATE DATABASE ... TEMPLATE`, menos de un segundo) y pytest la usa con `--reuse-db`. No se reutiliza la base de la corrida anterior porque los tests con `transaction=True` vacían las tablas al terminar, incluidos los datos que cargan las migraciones; con `--reuse-db` solo, `test_la_migracion_deja_el_contador_listo_para_el_a_1001` falla.
- **Chequeos previos:** antes de empezar comprueba que cada fragmento aparece una sola vez en el archivo. Si cambiás el código y un fragmento ya no coincide, el script avisa cuál es: actualizá esa mutación en el script. Los tests de cada grupo se corren también sin mutaciones, a la par de las primeras mutaciones; si alguno falla, la corrida se corta sin informar resultados. El control de un grupo se saltea si sus tests ya están dentro de los de otro grupo elegido: los de `estados`, `modificacion` y `fechas` están dentro de `apps/pedidos`.
- **Seguridad:** el código del repo no se modifica nunca. La mutación se escribe en la copia del worker y se restaura ahí mismo al terminar cada corrida. Al final, el script comprueba que los archivos del repo no cambiaron. Con Ctrl+C corta los procesos de pytest y borra las copias y las bases de los workers. Los procesos hijos corren con `PYTHONDONTWRITEBYTECODE=1`, así Python nunca usa un `.pyc` de otra versión del archivo.
- **Paralelismo y concurrencia:** con varios workers, un test de concurrencia podría no llegar a provocar la carrera por la carga de la máquina, y una mutación de bloqueos sobreviviría por azar. Por eso las que sobreviven se repiten solas, sin otros workers, antes de darlas por no detectadas.
- **Agregar una mutación:** se suma una `Mutacion(nombre, original, mutado)` al grupo que corresponda. Si la mutación no cambia el comportamiento, se marca con `equivalente=True`. Si muta otro archivo que el del grupo, se indica con `archivo=`: el grupo `panel` muta `selectors.py` y también `proximo_reparto` y `hoy_en_cordoba` de `fechas.py`.

### Última corrida completa

Corrida del **9 de diciembre de 2026** (11:48), con todos los grupos, 2 workers y la base
local de Postgres en el puerto 5433. **Tiempo real total: 7 min 5 s** (425,2 s medidos con
`/usr/bin/time`). Ninguna mutación no equivalente sobrevivió y el script terminó con código 0.

| Grupo | Archivo mutado | Tests | Mutantes | Muertos | Sobrevivientes | Equivalentes | Puntaje |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `servicios` | `services.py` (`crear_pedido`) | `apps/pedidos` (626) | 20 | 20 | 0 | 0 | 100 % |
| `estados` | `services.py` (cambio de estado) | `test_cambiar_estado.py` (77) | 14 | 14 | 0 | 0 | 100 % |
| `modificacion` | `services.py` (modificar y cancelar) | `test_modificar_cancelar.py` (126) | 22 | 22 | 0 | 0 | 100 % |
| `fechas` | `fechas.py` | `test_fechas.py` (59) | 11 | 10 | 0 | 1 | 100 % |
| `panel` | `selectors.py` y `fechas.py` | `test_panel.py` (63) | 22 | 22 | 0 | 0 | 100 % |
| `consolidado` | `selectors.py` | `test_consolidado.py` (37) | 14 | 13 | 0 | 1 | 100 % |
| **Total** | | | **103** | **101** | **0** | **2** | **100 %** |

- **Puntaje** = muertos / (mutantes − equivalentes). Contando las equivalentes como no
  detectadas, el puntaje bruto es 101 / 103 = 98,1 %.
- Las dos que no hacen fallar ningún test son equivalentes: no cambian el comportamiento.
  - `fechas.py:40`, `_DIAS_A_REVISAR = range(1, 9)` → `range(0, 9)`. Revisar también el
    día del pedido no cambia nada: el corte del reparto de hoy fue ayer, así que
    `momento < corte` siempre es falso y hoy nunca se elige.
  - `selectors.py:119`, sin el filtro de zona de los pedidos en `_filtrar_por_entrega`.
    Para el consolidado no cambia el resultado: las hojas se filtran por zona y las filas y
    los totales se agrupan por la zona de cada pedido, así que el filtro solo achica la
    consulta. La misma línea la usan el panel y el listado, donde sí importa: la mutación
    «Zona: los indicadores ignoran la zona» del grupo `panel` la detecta.
- Las 103 filas de las tablas de abajo salieron iguales a las de la corrida anterior: mismo
  resultado y mismo primer test en cada mutación.

### Tiempos

Medidos en la misma máquina (4 núcleos, Postgres local), con las 67 mutaciones de los cuatro grupos:

| Versión del script | Tiempo |
| --- | --- |
| Antes: toda la app sin `-x`, base nueva en cada corrida, una mutación por vez | 59 min 27 s |
| Con `-x` y base clonada de la plantilla, 1 worker | 6 min 14 s |
| Ídem, 2 workers (por defecto) | 4 min 33 s |
| Ídem, 3 workers | 5 min 16 s |

Antes, por grupo, se estimaba multiplicando lo que tarda una corrida de sus tests por la cantidad de mutaciones más una: `servicios` unos 30 min (86 s × 21), `estados` unos 9 min (36 s × 15), `modificacion` unos 11 min (28 s × 23) y `fechas` unos 17 s (1,4 s × 12). Ahora, cada grupo solo con 2 workers: `servicios` 3 min 47 s, `estados` 59 s, `modificacion` 2 min 17 s y `fechas` 51 s. En los grupos chicos pesa el arranque, que crea y migra la plantilla. Una sola mutación por nombre tarda unos 40 s.

La mayor parte de la mejora viene de `-x`. Cuando una mutación se detecta, pytest corta en el primer test que falla, y pytest-django deja los tests con `transaction=True`, los más lentos, para el final. Con más de 2 workers la corrida se vuelve más lenta: cada pytest usa un núcleo y Postgres compite por los mismos 4.

Las corridas con 1, 2 y 3 workers dieron exactamente las mismas tablas, con el mismo primer test en cada mutación. Con el grupo `panel` (HU-15) eran 89 mutaciones, y la corrida completa con 2 workers tardaba 5 min 28 s. El grupo `consolidado` (HU-16) suma 14 más, que solo tardan unos 40 s. La corrida completa del 9 de diciembre, con las 103 mutaciones de los seis grupos, tardó 7 min 5 s (ver «Última corrida completa»).

### `crear_pedido` (`services.py`), contra los 626 tests de `apps/pedidos`

| Mutación | Detectada | Primer test que la detecta |
| --- | --- | --- |
| Sin `select_for_update` en los productos | Sí | `test_modificar_cancelar.py::test_rn06_bloquea_los_productos_viejos_y_nuevos_en_orden_de_id` |
| Sin bloqueo del cliente | Sí | `test_crear_pedido.py::test_rn04_dos_pedidos_simultaneos_del_mismo_cliente_y_fecha` |
| RN-01: `>=` cambiado por `>` en el mínimo | Sí | `test_crear_pedido.py::test_rn01_total_igual_al_minimo_se_confirma[igual-al-total]` |
| RN-02: fecha de entrega = día del pedido | Sí | `test_api.py::test_el_cliente_confirma_un_pedido_y_recibe_numero_fecha_corte_y_total` |
| RN-04: cuenta también los pedidos cancelados | Sí | `test_crear_pedido.py::test_rn04_si_el_primero_esta_cancelado_se_permite_uno_nuevo` |
| RN-04: sin el chequeo | Sí | `test_api.py::test_rn04_segundo_pedido_misma_fecha_responde_409_con_el_numero` |
| RN-05: toma el precio de cualquier lista | Sí | `test_crear_pedido.py::test_rn05_pedir_un_producto_sin_precio_en_la_lista_devuelve_400` |
| RN-06: `<=` cambiado por `<` en el stock | Sí | `test_crear_pedido.py::test_rn06_pedir_justo_todo_el_stock_se_permite_y_lo_deja_en_cero` |
| RN-06: no reserva el stock | Sí | `test_crear_pedido.py::test_rn06_confirmar_descuenta_el_stock` |
| RN-06: informa la posición del ítem en vez del id del producto | Sí | `test_api.py::test_los_errores_de_regla_responden_status_codigo_e_item[RN-06-sin-stock-suficiente]` |
| RN-06: el error no informa el ítem | Sí | `test_api.py::test_los_errores_de_regla_responden_status_codigo_e_item[RN-06-sin-stock-suficiente]` |
| RN-07: el tope 999 queda excluido | Sí | `test_crear_pedido.py::test_rn07_cantidades_en_los_bordes_se_aceptan[999]` |
| RN-07: sin chequeo de número entero | Sí | `test_api.py::test_los_errores_de_regla_responden_status_codigo_e_item[RN-07-cantidad-decimal]` |
| RN-07: sin chequeo de productos repetidos | Sí | `test_crear_pedido.py::test_rn07_producto_repetido_devuelve_400_con_el_id_del_producto` |
| RN-07: sin chequeo de pedido vacío | Sí | `test_api.py::test_los_errores_de_regla_responden_status_codigo_e_item[RN-07-sin-items]` |
| RN-08: el total arranca en $1 en vez de $0 | Sí | `test_api.py::test_el_cliente_confirma_un_pedido_y_recibe_numero_fecha_corte_y_total` |
| RN-09: sin chequeo de categoría inactiva | Sí | `test_crear_pedido.py::test_rn09_pedir_un_producto_de_categoria_inactiva_devuelve_400` |
| RN-09: sin chequeo de cliente inactivo | Sí | `test_api.py::test_rn09_un_comercio_inactivo_recibe_403_con_el_motivo` |
| RN-09: sin chequeo de lista inactiva | Sí | `test_crear_pedido.py::test_rn09_un_cliente_con_la_lista_inactiva_recibe_403` |
| Orden: RN-06 antes que RN-04 | Sí | `test_crear_pedido.py::test_las_reglas_se_aplican_en_el_orden_definido[pedido-duplicado-antes-que-stock]` |

Las 20 mutaciones hacen fallar al menos un test. En la primera corrida, "sin bloqueo del cliente" no hacía fallar ninguno (ver la sección de concurrencia); se corrigió el test y ahora falla.

Al sumar la modificación se arreglaron dos fragmentos del script que ya no funcionaban en la versión anterior: el de RN-02 aparecía dos veces en `services.py` y el de "bloquea los pedidos sin orden de id" no coincidía con el código formateado por `ruff`. Los dos se reescribieron para que aparezcan exactamente una vez.

### Cambio de estado (`services.py`), contra los 77 tests de `test_cambiar_estado.py`

| Mutación | Detectada | Primer test que la detecta |
| --- | --- | --- |
| Sin `select_for_update` en los pedidos | Sí | `test_cambiar_estado.py::test_masivo_bloquea_los_pedidos_en_orden_de_id` |
| Bloquea los pedidos sin orden de id | Sí | `test_cambiar_estado.py::test_masivo_si_uno_no_puede_no_cambia_ninguno_y_lista_todos_los_que_fallan` |
| RN-10: acepta cualquier transición | Sí | `test_cambiar_estado.py::test_rn10_cada_transicion_invalida_da_409_y_no_cambia_nada[CONFIRMADO-CONFIRMADO]` |
| RN-10: acepta quedarse en el mismo estado | Sí | `test_cambiar_estado.py::test_rn10_cada_transicion_invalida_da_409_y_no_cambia_nada[CONFIRMADO-CONFIRMADO]` |
| RN-10: el individual no valida la transición | Sí | `test_cambiar_estado.py::test_rn10_cada_transicion_invalida_da_409_y_no_cambia_nada[CONFIRMADO-CONFIRMADO]` |
| RN-10: un cliente puede cambiar el estado | Sí | `test_cambiar_estado.py::test_rn10_un_cliente_no_puede_cambiar_el_estado` |
| RN-10: no guarda el historial | Sí | `test_cambiar_estado.py::test_rn10_cada_transicion_valida_cambia_el_estado_y_deja_historial[CONFIRMADO-EN_PREPARACION]` |
| RN-10: el historial no guarda el motivo | Sí | `test_cambiar_estado.py::test_rn10_cada_transicion_valida_cambia_el_estado_y_deja_historial[CONFIRMADO-EN_PREPARACION]` |
| RN-10: el masivo cambia los que puede (parcial) | Sí | `test_cambiar_estado.py::test_masivo_si_uno_no_puede_no_cambia_ninguno_y_lista_todos_los_que_fallan` |
| RN-10: el masivo informa solo el primer pedido que falla | Sí | `test_cambiar_estado.py::test_masivo_si_uno_no_puede_no_cambia_ninguno_y_lista_todos_los_que_fallan` |
| Acepta cancelaciones | Sí | `test_cambiar_estado.py::test_las_cancelaciones_no_se_hacen_por_el_cambio_de_estado[CONFIRMADO]` |
| RN-06: NO_ENTREGADO no devuelve el stock | Sí | `test_cambiar_estado.py::test_rn06_no_entregado_devuelve_el_stock` |
| RN-06: devuelve el stock con cualquier cambio | Sí | `test_cambiar_estado.py::test_rn06_los_demas_cambios_no_tocan_el_stock[CONFIRMADO-EN_PREPARACION]` |
| RN-06: devuelve el stock de todos los pedidos | Sí | `test_cambiar_estado.py::test_rn06_no_entregado_devuelve_solo_lo_de_ese_pedido` |

Las 14 mutaciones hacen fallar al menos un test. En la primera corrida, "NO_ENTREGADO no devuelve el stock" borraba la línea y dejaba el `if` vacío: fallaba por un error de sintaxis y no por los tests. Ahora la reemplaza por `pass`.

### Modificar y cancelar (`services.py`), contra los 126 tests de `test_modificar_cancelar.py`

| Mutación | Detectada | Primer test que la detecta |
| --- | --- | --- |
| RN-03: se modifica y cancela libremente después del corte | Sí | `test_modificar_cancelar.py::test_rn03_despues_del_corte_nadie_modifica[CLIENTE-en-el-corte]` |
| RN-03: se modifica un pedido que no está CONFIRMADO | Sí | `test_modificar_cancelar.py::test_rn03_solo_se_modifica_un_pedido_confirmado_aunque_falte_para_el_corte[EN_PREPARACION]` |
| RN-03: el cliente toca pedidos ajenos | Sí | `test_modificar_cancelar.py::test_rn03_un_cliente_no_modifica_un_pedido_ajeno` |
| Modificar sin bloquear el pedido | Sí | `test_modificar_cancelar.py::test_modificar_y_cancelar_el_mismo_pedido_a_la_vez` |
| Cancelar sin bloquear el pedido | Sí | `test_modificar_cancelar.py::test_modificar_y_cancelar_el_mismo_pedido_a_la_vez` |
| RN-09: no valida el comercio al modificar | Sí | `test_modificar_cancelar.py::test_rn09_un_comercio_inactivo_no_puede_modificar` |
| RN-05: los ítems sin cambios toman el precio vigente | Sí | `test_modificar_cancelar.py::test_rn05_los_items_sin_cambios_conservan_su_precio_y_los_cambiados_toman_el_vigente` |
| RN-05 y RN-09: cambiar la cantidad cuenta como sin cambios | Sí | `test_modificar_cancelar.py::test_rn03_modificar_antes_del_corte_funciona_para_los_tres_roles[CLIENTE]` |
| RN-06: exige stock para la cantidad total, no la diferencia | Sí | `test_modificar_cancelar.py::test_rn06_se_puede_llegar_al_stock_mas_lo_ya_reservado` |
| RN-06: no ajusta el stock al modificar | Sí | `test_modificar_cancelar.py::test_rn03_modificar_antes_del_corte_funciona_para_los_tres_roles[CLIENTE]` |
| RN-06: no bloquea los productos que se sacan | Sí | `test_modificar_cancelar.py::test_rn03_modificar_antes_del_corte_funciona_para_los_tres_roles[CLIENTE]` |
| RN-01: no exige el mínimo al modificar | Sí | `test_modificar_cancelar.py::test_rn01_modificar_bajando_del_minimo_se_rechaza` |
| RN-01: usa la zona actual del cliente y no la del pedido | Sí | `test_modificar_cancelar.py::test_rn01_usa_el_minimo_de_la_zona_copiada_en_el_pedido` |
| No registra la modificación | Sí | `test_modificar_cancelar.py::test_rn03_modificar_antes_del_corte_funciona_para_los_tres_roles[CLIENTE]` |
| Registra una modificación aunque nada cambie | Sí | `test_modificar_cancelar.py::test_modificar_sin_cambios_no_guarda_nada` |
| RN-10: cancelar no valida la transición | Sí | `test_modificar_cancelar.py::test_rn10_despachado_o_final_no_se_cancela_409[DESPACHADO-permitidos0]` |
| RN-06: cancelar no devuelve el stock | Sí | `test_modificar_cancelar.py::test_rn03_cancelar_antes_del_corte_sin_motivo_para_los_tres_roles[CLIENTE]` |
| RN-11: cualquiera cancela después del corte | Sí | `test_modificar_cancelar.py::test_rn11_despues_del_corte_sin_motivo_devuelve_400[none]` |
| RN-11: el operador cancela después del corte | Sí | `test_modificar_cancelar.py::test_rn11_despues_del_corte_un_operador_recibe_403` |
| RN-11: el motivo no es obligatorio | Sí | `test_modificar_cancelar.py::test_rn11_despues_del_corte_sin_motivo_devuelve_400[none]` |
| puede_cancelar: el operador también después del corte | Sí | `test_modificar_cancelar.py::test_el_detalle_dice_lo_mismo_que_los_servicios[OPERADOR-CONFIRMADO-en-el-corte]` |
| puede_cancelar: no mira TRANSICIONES | Sí | `test_modificar_cancelar.py::test_el_detalle_dice_lo_mismo_que_los_servicios[ADMIN-DESPACHADO-antes]` |

Las 22 mutaciones hacen fallar al menos un test.

### `fechas.py`, contra los 59 tests de `test_fechas.py`

| Mutación | Detectada | Primer test que la detecta |
| --- | --- | --- |
| El instante exacto del corte llega (`<` cambiado por `<=`) | Sí | `test_fechas.py::test_rn02_zona_norte_martes_y_viernes_corte_18[lun-18:00-exacto-sale-viernes]` |
| `llega_al_corte` con `<=` | Sí | `test_fechas.py::test_rn02_llega_al_corte_solo_si_es_anterior[exacto]` |
| No convierte el momento a hora de Córdoba | Sí | `test_fechas.py::test_rn02_el_momento_se_convierte_a_hora_de_cordoba[utc-martes-es-lunes-en-cordoba]` |
| Zona horaria UTC en vez de Córdoba | Sí | `test_fechas.py::test_rn02_el_corte_en_utc_es_tres_horas_despues` |
| El corte es el mismo día del reparto (no el anterior) | Sí | `test_fechas.py::test_rn02_el_corte_es_el_dia_anterior_a_la_hora_de_corte[martes-corte-el-lunes-18]` |
| El corte es dos días antes | Sí | `test_fechas.py::test_rn02_el_corte_es_el_dia_anterior_a_la_hora_de_corte[martes-corte-el-lunes-18]` |
| Busca repartos solo en los próximos 7 días (no 8) | Sí | `test_fechas.py::test_rn02_zona_que_reparte_un_solo_dia[exacto-espera-una-semana]` |
| Ignora los días de reparto de la zona | Sí | `test_fechas.py::test_rn02_zona_norte_martes_y_viernes_corte_18[lun-18:00-exacto-sale-viernes]` |
| Sin chequeo de zona sin días | Sí | `test_fechas.py::test_rn02_zona_sin_dias_de_reparto_no_permite_pedir[lista-vacia]` |
| Acepta momentos sin zona horaria | Sí | `test_fechas.py::test_un_momento_sin_zona_horaria_es_un_error_de_programacion` |
| Busca repartos desde el mismo día (no desde mañana) | No (equivalente) | — |

La última mutación es **equivalente**: no cambia el comportamiento, así que ningún test puede detectarla. El corte de un reparto de hoy fue ayer a la hora de corte, y eso siempre es anterior a cualquier momento de hoy, por lo que ese día nunca se elige. El código empieza a buscar desde mañana solo para que la intención quede clara.

### Panel del día (`selectors.py` y `fechas.py`), contra los 63 tests de `test_panel.py`

| Mutación | Detectada | Primer test que la detecta |
| --- | --- | --- |
| Indicadores: cuentan los cancelados | Sí | `test_panel.py::test_cancelados_y_no_entregados_no_cuentan_en_los_indicadores[CANCELADO]` |
| Indicadores: cuentan los no entregados | Sí | `test_panel.py::test_cancelados_y_no_entregados_no_cuentan_en_los_indicadores[NO_ENTREGADO]` |
| Indicadores: ignoran el filtro de estado | Sí | `test_panel.py::test_estado_filtra_cantidad_monto_y_bultos` |
| Por estado: aplica el filtro de estado | Sí | `test_panel.py::test_por_estado_cuenta_cada_estado_incluidos_los_que_no_se_preparan` |
| Bultos: cuenta ítems en vez de sumar cantidades | Sí | `test_panel.py::test_bultos_suma_las_cantidades_de_todos_los_items_de_todos_los_pedidos` |
| Bultos: sin el filtro de estados | Sí | `test_panel.py::test_cancelados_y_no_entregados_no_cuentan_en_los_indicadores[CANCELADO]` |
| Monto: sin el filtro de estados | Sí | `test_panel.py::test_cancelados_y_no_entregados_no_cuentan_en_los_indicadores[CANCELADO]` |
| Monto: null en vez de 0 sin pedidos | Sí | `test_panel.py::test_sin_pedidos_los_indicadores_dan_cero` |
| Fecha: trae también las fechas posteriores | Sí | `test_panel.py::test_fecha_solo_cuenta_los_pedidos_de_esa_fecha_de_entrega` |
| Zona: los indicadores ignoran la zona | Sí | `test_panel.py::test_zona_solo_cuenta_los_pedidos_de_esa_zona` |
| Sin pedido: trae comercios inactivos | Sí | `test_panel.py::test_no_trae_comercios_inactivos` |
| Sin pedido: ignora los días de reparto de la zona | Sí | `test_panel.py::test_no_trae_comercios_de_zonas_que_no_reparten_ese_dia` |
| Sin pedido: un pedido cancelado cuenta como que pidió | Sí | `test_panel.py::test_un_comercio_con_el_pedido_cancelado_todavia_no_pidio` |
| Sin pedido: un pedido de cualquier fecha cuenta | Sí | `test_panel.py::test_un_pedido_de_otra_fecha_no_cuenta` |
| Sin pedido: ignora la zona | Sí | `test_panel.py::test_con_zona_solo_trae_los_de_esa_zona` |
| Sin pedido: sin orden por nombre | Sí | `test_panel.py::test_con_zona_solo_trae_los_de_esa_zona` |
| Fecha por defecto: también las zonas inactivas | Sí | `test_panel.py::test_fecha_por_defecto_ignora_las_zonas_inactivas` |
| Fecha por defecto: ignora la zona elegida | Sí | `test_panel.py::test_fecha_por_defecto_con_zona_es_el_proximo_reparto_de_esa_zona` |
| Fecha por defecto: sin días de reparto da None | Sí | `test_panel.py::test_fecha_por_defecto_sin_dias_de_reparto_es_hoy` |
| Próximo reparto: no incluye hoy | Sí | `test_panel.py::test_proximo_reparto_es_el_primer_dia_de_reparto_desde_hoy_incluido[martes-hoy]` |
| Próximo reparto: busca solo 6 días | Sí | `test_panel.py::test_proximo_reparto_de_una_zona_de_un_solo_dia_puede_ser_en_seis_dias` |
| Hoy en UTC y no en hora de Córdoba | Sí | `test_panel.py::test_hoy_es_la_fecha_en_hora_de_cordoba` |

Las 22 mutaciones hacen fallar al menos un test. El grupo solo tarda unos 55 segundos.

### Consolidado de armado (`selectors.py`), contra los 37 tests de `test_consolidado.py`

| Mutación | Detectada | Primer test que la detecta |
| --- | --- | --- |
| RN-13: cuenta los despachados | Sí | `test_consolidado.py::test_rn13_cancelados_despachados_entregados_y_no_entregados_no_entran[DESPACHADO]` |
| RN-13: deja afuera EN_PREPARACION | Sí | `test_consolidado.py::test_rn13_confirmado_y_en_preparacion_entran[EN_PREPARACION]` |
| RN-13: cuenta todos los estados | Sí | `test_consolidado.py::test_rn13_cancelados_despachados_entregados_y_no_entregados_no_entran[CANCELADO]` |
| RN-13: trae también las fechas posteriores | Sí | `test_consolidado.py::test_rn13_excluye_otras_fechas` |
| RN-13: los pedidos no se filtran por zona | No (equivalente) | — |
| Con zona: ignora la zona elegida | Sí | `test_consolidado.py::test_rn13_vacio_con_zona_es_una_hoja_sin_filas` |
| Sin zona: trae también las zonas sin pedidos | Sí | `test_consolidado.py::test_rn13_vacio_sin_zona_no_trae_hojas` |
| Hojas sin orden por nombre de zona | Sí | `test_consolidado.py::test_sin_zona_hay_una_hoja_por_zona_con_pedidos_ordenadas_por_nombre` |
| Cada hoja trae las filas de todas las zonas | Sí | `test_consolidado.py::test_sin_zona_hay_una_hoja_por_zona_con_pedidos_ordenadas_por_nombre` |
| Cantidad de pedidos sin distinct (cuenta ítems) | Sí | `test_consolidado.py::test_cada_hoja_tiene_sus_pedidos_y_bultos_y_el_total_suma_las_hojas` |
| Total de bultos cuenta los pedidos excluidos | Sí | `test_consolidado.py::test_rn13_cancelados_despachados_entregados_y_no_entregados_no_entran[CANCELADO]` |
| Filas: cuentan ítems en vez de sumar cantidades | Sí | `test_consolidado.py::test_rn13_ejemplo_dos_pedidos_con_2_y_4_bultos_de_yerba_dan_6` |
| Filas: sin orden por categoría | Sí | `test_consolidado.py::test_las_filas_van_por_categoria_y_nombre` |
| Total general: solo la primera hoja | Sí | `test_consolidado.py::test_cada_hoja_tiene_sus_pedidos_y_bultos_y_el_total_suma_las_hojas` |

Las 13 mutaciones no equivalentes hacen fallar al menos un test. "Los pedidos no se filtran por zona" es **equivalente**: las filas y los totales se agrupan por la zona de cada pedido y las hojas ya se filtran por la zona elegida, así que ese filtro solo achica la consulta. Se deja para que quede escrito. El grupo solo tarda unos 40 segundos.

## Lo que no se cubre y por qué

| Qué | Por qué |
| --- | --- |
| Zona sin días de reparto desde `crear_pedido` | La base no permite guardar una zona así (restricción `zona_con_al_menos_un_dia_de_reparto`). El error de RN-02 se prueba en `test_fechas.py` con una zona sin guardar. |
| Ausencia de deadlocks | No se puede reproducir de forma confiable en un test. Se previene con el orden fijo de los bloqueos, documentado en `services.py`. |
| Concurrencia demostrada formalmente | Los tests prueban escenarios concretos (2 y 4 transacciones). La barrera asegura que la carrera ocurra en esos escenarios, pero no demuestra que no haya otras intercalaciones problemáticas. |
| Feriados | Fuera del MVP: un día de reparto que cae en feriado se trata como cualquier otro. |
| Mutaciones exhaustivas | Las mutaciones se eligieron a mano (una por regla y por límite), no con una herramienta que genere todas las posibles. |
