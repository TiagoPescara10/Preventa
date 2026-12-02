# Estrategia de pruebas

Cómo se prueban las reglas de negocio de pedidos (HU-09): qué casos se eligieron y por qué, cómo se prueba la concurrencia y cómo se comprobó que los tests detectan errores (pruebas de mutación). Cubre `apps/pedidos/fechas.py` (RN-02) y `apps/pedidos/services.py` (`crear_pedido`, el cambio de estado de HU-13 y la modificación y cancelación de HU-12 y HU-14).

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
| `tests/test_modificar_cancelar.py` | `modificar_pedido` y `cancelar_pedido`: RN-03 y RN-11 por rol y alrededor del corte, lo que se reaplica de crear (RN-01, RN-05, RN-06, RN-07, RN-08, RN-09), atomicidad, concurrencia, que `puede_modificar` y `puede_cancelar` del detalle digan lo mismo que los servicios, y los endpoints `/items/` y `/cancelar/` | 125 |
| `tests/test_api.py` | `POST /api/v1/pedidos/`: formato de la respuesta, status, código e ítem de cada error, permisos | 22 |
| `tests/test_models.py` | Restricciones de la base (respaldo de RN-04, RN-07, RN-08, RN-10 y RN-14) | 50 |
| `tests/test_services.py` | Numeración correlativa (RN-14), incluida la concurrencia | 5 |
| `tests/test_admin.py` | El admin de Django es de solo lectura | 6 |
| `core/tests/test_matriz_permisos.py` | Cada endpoint × cada rol (incluidas las filas "crear pedido", "avanzar estado", "modificar" y "cancelar") | — |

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

Para comprobar que los tests detectan errores reales se introdujo a propósito un error por vez en el código ("mutación"), se corrieron los tests y se contó cuántos fallan. Un mutante que no hace fallar ningún test indica un hueco en las pruebas. Las mutaciones se eligieron a mano, una por cada regla y cada límite importante.

### Cómo correrlas

El script `backend/scripts/mutaciones.py` aplica cada mutación reemplazando un fragmento del código, corre los tests, cuenta cuántos fallan y restaura el archivo original. Se corre desde `backend/`, con la base de tests disponible:

```bash
cd backend
.venv/bin/python scripts/mutaciones.py              # todos los grupos
.venv/bin/python scripts/mutaciones.py servicios    # crear_pedido: unos 15 minutos
.venv/bin/python scripts/mutaciones.py estados      # cambio de estado: unos 8 minutos
.venv/bin/python scripts/mutaciones.py modificacion # modificar y cancelar: unos 12 minutos
.venv/bin/python scripts/mutaciones.py fechas       # fecha de entrega: unos 10 segundos
```

- **Salida:** imprime las tablas de esta sección en Markdown, listas para pegar acá.
- **Código de salida:** termina con código 1 si alguna mutación no equivalente no hace fallar ningún test, y lista cuáles son.
- **Chequeos previos:** antes de empezar comprueba que los tests pasan sin mutaciones y que cada fragmento aparece una sola vez en el archivo. Si cambiás el código y un fragmento ya no coincide, el script avisa cuál es: actualizá esa mutación en el script.
- **Seguridad:** antes de mutar guarda una copia `<archivo>.orig` y restaura el original al terminar, también con Ctrl+C. Si encuentra una copia de una corrida que se cortó (por ejemplo, porque se cerró la terminal), no arranca: revisá el archivo con `git diff`, restauralo y borrá la copia.
- **No correrlo mientras se edita el código:** durante la corrida, el archivo de `services.py` o `fechas.py` tiene el código mutado.
- **Agregar una mutación:** se suma una `Mutacion(nombre, original, mutado)` al grupo que corresponda. Si la mutación no cambia el comportamiento, se marca con `equivalente=True`.

### `crear_pedido` (`services.py`), contra los 504 tests de `apps/pedidos`

| Mutación | Tests que fallan |
| --- | --- |
| Sin `select_for_update` en los productos | 3 |
| Sin bloqueo del cliente | 1 |
| RN-01: `>=` cambiado por `>` en el mínimo | 4 |
| RN-02: fecha de entrega = día del pedido | 71 |
| RN-04: cuenta también los pedidos cancelados | 2 |
| RN-04: sin el chequeo | 7 |
| RN-05: toma el precio de cualquier lista | 5 |
| RN-06: `<=` cambiado por `<` en el stock | 4 |
| RN-06: no reserva el stock | 53 |
| RN-06: informa la posición del ítem en vez del id del producto | 9 |
| RN-06: el error no informa el ítem | 9 |
| RN-07: el tope 999 queda excluido | 1 |
| RN-07: sin chequeo de número entero | 7 |
| RN-07: sin chequeo de productos repetidos | 3 |
| RN-07: sin chequeo de pedido vacío | 3 |
| RN-08: el total arranca en $1 en vez de $0 | 41 |
| RN-09: sin chequeo de categoría inactiva | 1 |
| RN-09: sin chequeo de cliente inactivo | 10 |
| RN-09: sin chequeo de lista inactiva | 4 |
| Orden: RN-06 antes que RN-04 | 1 |

Las 20 mutaciones hacen fallar al menos un test. En la primera corrida, "sin bloqueo del cliente" no hacía fallar ninguno (ver la sección de concurrencia); se corrigió el test y ahora falla. Los números subieron respecto de la corrida anterior porque `modificar_pedido` reutiliza las validaciones de `crear_pedido` (precios, stock, total y mínimo), así que sus tests también las ejercitan.

Al sumar la modificación se arreglaron dos fragmentos del script que ya no funcionaban en la versión anterior: el de RN-02 aparecía dos veces en `services.py` y el de "bloquea los pedidos sin orden de id" no coincidía con el código formateado por `ruff`. Los dos se reescribieron para que aparezcan exactamente una vez.

### Cambio de estado (`services.py`), contra los 77 tests de `test_cambiar_estado.py`

| Mutación | Tests que fallan |
| --- | --- |
| Sin `select_for_update` en los pedidos | 4 |
| Bloquea los pedidos sin orden de id | 3 |
| RN-10: acepta cualquier transición | 37 |
| RN-10: acepta quedarse en el mismo estado | 9 |
| RN-10: el individual no valida la transición | 32 |
| RN-10: un cliente puede cambiar el estado | 2 |
| RN-10: no guarda el historial | 13 |
| RN-10: el historial no guarda el motivo | 5 |
| RN-10: el masivo cambia los que puede (parcial) | 4 |
| RN-10: el masivo informa solo el primer pedido que falla | 2 |
| Acepta cancelaciones | 8 |
| RN-06: NO_ENTREGADO no devuelve el stock | 4 |
| RN-06: devuelve el stock con cualquier cambio | 4 |
| RN-06: devuelve el stock de todos los pedidos | 1 |

Las 14 mutaciones hacen fallar al menos un test. En la primera corrida, "NO_ENTREGADO no devuelve el stock" borraba la línea y dejaba el `if` vacío: fallaba por un error de sintaxis y no por los tests. Ahora la reemplaza por `pass`.

### Modificar y cancelar (`services.py`), contra los 125 tests de `test_modificar_cancelar.py`

| Mutación | Tests que fallan |
| --- | --- |
| RN-03: se modifica y cancela libremente después del corte | 17 |
| RN-03: se modifica un pedido que no está CONFIRMADO | 10 |
| RN-03: el cliente toca pedidos ajenos | 2 |
| Modificar sin bloquear el pedido | 1 |
| Cancelar sin bloquear el pedido | 2 |
| RN-09: no valida el comercio al modificar | 1 |
| RN-05: los ítems sin cambios toman el precio vigente | 3 |
| RN-05 y RN-09: cambiar la cantidad cuenta como sin cambios | 14 |
| RN-06: exige stock para la cantidad total, no la diferencia | 4 |
| RN-06: no ajusta el stock al modificar | 10 |
| RN-06: no bloquea los productos que se sacan | 14 |
| RN-01: no exige el mínimo al modificar | 1 |
| RN-01: usa la zona actual del cliente y no la del pedido | 1 |
| No registra la modificación | 10 |
| Registra una modificación aunque nada cambie | 1 |
| RN-10: cancelar no valida la transición | 15 |
| RN-06: cancelar no devuelve el stock | 10 |
| RN-11: cualquiera cancela después del corte | 13 |
| RN-11: el operador cancela después del corte | 6 |
| RN-11: el motivo no es obligatorio | 5 |
| puede_cancelar: el operador también después del corte | 6 |
| puede_cancelar: no mira TRANSICIONES | 10 |

Las 22 mutaciones hacen fallar al menos un test.

### `fechas.py`, contra los 59 tests de `test_fechas.py`

| Mutación | Tests que fallan |
| --- | --- |
| El instante exacto del corte llega (`<` cambiado por `<=`) | 17 |
| `llega_al_corte` con `<=` | 2 |
| No convierte el momento a hora de Córdoba | 3 |
| Zona horaria UTC en vez de Córdoba | 6 |
| El corte es el mismo día del reparto (no el anterior) | 24 |
| El corte es dos días antes | 31 |
| Busca repartos solo en los próximos 7 días (no 8) | 5 |
| Ignora los días de reparto de la zona | 26 |
| Sin chequeo de zona sin días | 2 |
| Acepta momentos sin zona horaria | 1 |
| Busca repartos desde el mismo día (no desde mañana) | 0 (equivalente) |

La última mutación es **equivalente**: no cambia el comportamiento, así que ningún test puede detectarla. El corte de un reparto de hoy fue ayer a la hora de corte, y eso siempre es anterior a cualquier momento de hoy, por lo que ese día nunca se elige. El código empieza a buscar desde mañana solo para que la intención quede clara.

## Lo que no se cubre y por qué

| Qué | Por qué |
| --- | --- |
| Zona sin días de reparto desde `crear_pedido` | La base no permite guardar una zona así (restricción `zona_con_al_menos_un_dia_de_reparto`). El error de RN-02 se prueba en `test_fechas.py` con una zona sin guardar. |
| Ausencia de deadlocks | No se puede reproducir de forma confiable en un test. Se previene con el orden fijo de los bloqueos, documentado en `services.py`. |
| Concurrencia demostrada formalmente | Los tests prueban escenarios concretos (2 y 4 transacciones). La barrera asegura que la carrera ocurra en esos escenarios, pero no demuestra que no haya otras intercalaciones problemáticas. |
| Feriados | Fuera del MVP: un día de reparto que cae en feriado se trata como cualquier otro. |
| Crear pedidos como ADMIN u OPERADOR a nombre de un cliente | Va en HU-11 (#68); por ahora se prueba que reciben 403. |
| Mutaciones exhaustivas | Las mutaciones se eligieron a mano (una por regla y por límite), no con una herramienta que genere todas las posibles. |
