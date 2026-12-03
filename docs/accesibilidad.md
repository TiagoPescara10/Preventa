# Accesibilidad, responsive y rendimiento

Revisión del issue #95. Se cargaron los datos demo (`seed_demo`, ver [demo.md](demo.md)) y
se recorrieron todas las pantallas con los cuatro usuarios demo: ADMIN, OPERADOR y los dos
CLIENTES. La meta es WCAG 2.2 nivel AA.

## Herramientas

| Qué | Herramienta | Alcance |
|---|---|---|
| Accesibilidad automática en el navegador | [axe-core](https://github.com/dequelabs/axe-core) 4.14.1 con Playwright en Chrome headless | Reglas WCAG 2.0, 2.1 y 2.2 A y AA, más las buenas prácticas de axe |
| Responsive | Script de Playwright que mide cada pantalla a 375, 768 y 1280 px de ancho | Scroll horizontal de la página, controles de menos de 44 px a 375 px, modales dentro de la pantalla y orden de los títulos |
| Teclado | Recorrido con Playwright usando solo el teclado (Tab, Shift+Tab, Enter, Espacio, Escape, sin clicks) | Flujos completos de compra, panel y cancelación |
| Contraste | Medición en el navegador con la fórmula de WCAG, sobre los colores ya calculados | Etiquetas de estado y textos grises |
| Tests automáticos | axe-core en Vitest, con [`src/test/axe.ts`](../frontend/src/test/axe.ts) | Componentes compartidos y pantallas principales, en cada `npm test` y en el CI |
| Rendimiento | `vite build`, antes y después de la carga diferida | Tamaño del JavaScript inicial |

## Qué se recorrió

- **30 pantallas × 3 anchos (90 combinaciones):**
  - login, vacío y con errores;
  - ADMIN: panel, consolidado, pedidos, nuevo pedido, detalle (confirmado, en preparación y cancelado), modificar, catálogo, clientes, productos, listas de precios, zonas y usuarios;
  - OPERADOR: panel, pedidos, detalle, catálogo, clientes y productos;
  - CLIENTES: catálogo, carrito, mis pedidos, detalle (confirmado y entregado) y modificar.
- **39 estados importantes a 375 y 1280 px:**
  - modales de alta abiertos y enviados vacíos (con errores): clientes, zonas, productos, categorías, listas y usuarios;
  - actualizar stock y desactivar usuario;
  - selección en lote y su diálogo de confirmación;
  - cancelar con motivo obligatorio, con y sin el motivo escrito;
  - cancelar como cliente;
  - pantallas vacías: consolidado y panel sin pedidos, búsquedas sin resultados en clientes, pedidos y catálogo, carrito vacío;
  - carrito bajo el mínimo y nuevo pedido sin cliente elegido;
  - login con credenciales incorrectas.
- **Teclado:**
  - CLIENTE: login, agregar del catálogo, cambiar la cantidad en el carrito, confirmar, y después abrir el pedido desde "Mis pedidos" y cancelarlo con motivo;
  - OPERADOR: elegir pedidos con Espacio, acción en lote, cerrar con Escape, volver a abrir y confirmar;
  - ADMIN: cancelar un pedido en preparación, primero sin motivo (error) y después con motivo.

## Resultados de axe

| | Antes | Después |
|---|---|---|
| Pantallas (90 combinaciones) | **2 reglas, 198 elementos** (detalle abajo) | **0** |
| Estados (modales, errores y vacíos) | (se recorrieron después de los arreglos) | **0** |
| Scroll horizontal de la página | 5 pantallas: panel (375 y 768 px), clientes, productos y usuarios (768 px) | **ninguna** |
| Controles de menos de 44 px a 375 px | 481 | **0** en las pantallas. Queda la × de los avisos (ver pendientes) |

Violaciones de antes:

- `label-content-name-mismatch` (serio), 126 elementos en el panel y en pedidos: el nombre
  accesible no contenía el texto visible (WCAG 2.5.3).
- `color-contrast` (serio), 72 elementos en el catálogo de los dos clientes: textos de
  productos sin stock por debajo de 4.5:1.

## Problemas encontrados y cómo se resolvieron

No cambió el comportamiento de ninguna pantalla: solo tamaños, nombres accesibles, foco y
la forma en que se descarga el código.

### Axe

| Problema | Arreglo |
|---|---|
| El teléfono del comercio en "Comercios sin pedido" del panel tenía `aria-label="Llamar a Kiosco Pepe (0351 …)"`: el nombre no empezaba con el número que se ve. Quien usa control por voz dice lo que ve y no funciona (WCAG 2.5.3). | El nombre ahora empieza con el texto visible: `"0351 452-1234: llamar a Kiosco Pepe"` ([PanelPage.tsx](../frontend/src/features/panel/PanelPage.tsx)). |
| Lo mismo en el botón "Ver sus pedidos" de cada fila de Pedidos (`aria-label="Ver solo los pedidos de …"`). | `"Ver sus pedidos: <comercio>"` ([PedidosPage.tsx](../frontend/src/features/pedidos/PedidosPage.tsx)). |
| Las tarjetas sin stock del catálogo tenían `opacity-80`. Bajaba el texto gris a 3.26:1 y la etiqueta "stock bajo" a 4.49:1. | Se sacó la opacidad. La tarjeta ya dice "Sin stock" con su etiqueta y el botón deshabilitado, así que no se pierde información ([TarjetaProducto.tsx](../frontend/src/features/catalogo/TarjetaProducto.tsx)). |

### Responsive

| Problema | Arreglo |
|---|---|
| Scroll horizontal de toda la página en el panel (375 y 768 px) y en clientes, productos y usuarios (768 px). Causa: el `<caption class="sr-only">` de las tablas es `position: absolute`. Sin un ancestro posicionado, se ubica respecto de la página y la ensancha, aunque esté dentro de un contenedor con scroll. | `relative` en el contenedor con scroll de cada tabla. |
| A 768 px las tablas de clientes, productos, usuarios, zonas, listas y precios estaban en un contenedor `overflow-hidden`, que cortaba columnas: entre ellas, "Acciones". | El contenedor pasa a `overflow-x-auto`: la tabla se desplaza dentro de su caja. Como se puede desplazar, también es una región enfocable con nombre (`role="region"`, `aria-label="Tabla de …"`, `tabIndex={0}`), para poder recorrerla con las flechas (regla `scrollable-region-focusable` de axe). |
| Controles de menos de 44 px a 375 px: botones (36), campos (42), chips de filtro (32), pestañas (38), "Abrir menú" (32), ícono del carrito (40), "Agregar" (40), enlaces con forma de botón (36 y 40), enlaces "← Volver" (20), casillas del panel y del catálogo (16), "Ver sus pedidos" (16), "Quitar selección", "Quitar" del carrito (28), los botones − y + de la cantidad (40) y los campos del login (42). | `min-h-11 sm:min-h-0` (44 px solo en el celular; desde 640 px quedan como estaban). Está en `Button` (`ALTO_TACTIL`), en `estiloControl`, en `Pestanas`, en los chips y en los enlaces con forma de botón. Los botones de cantidad son de 44 px en el celular y siguen en 40 desde `sm`. Los enlaces de texto y "Ver sus pedidos" agrandan el área con padding y margen negativo (`-my-3 py-3`), sin mover el diseño. Las casillas quedan dentro de un `<label>` de 44×44 con margen negativo (`AREA_CASILLA` en [TablaPanel.tsx](../frontend/src/features/panel/TablaPanel.tsx)). |
| Modales a 375 px | Ya entraban en la pantalla. No hubo cambios. |

### Teclado y foco

| Problema | Arreglo |
|---|---|
| Al cancelar un pedido desde el detalle, el botón "Cancelar pedido" desaparece y el foco quedaba en `<body>`. Con el teclado había que volver a recorrer la página desde el principio, y el lector de pantalla no anunciaba nada. | Si el foco se perdió cuando cambia el estado del pedido, [DetallePedido.tsx](../frontend/src/features/pedidos/DetallePedido.tsx) lo lleva al título "Pedido A-…" (`tabIndex={-1}`). Si el foco está en otro lado, no se toca. |

Lo que ya estaba bien y se verificó:

- El foco se ve en todos los controles recorridos con Tab (anillo o outline).
- Al cerrar un modal con Escape, el foco vuelve al botón que lo abrió. Se verificó en los 9 diálogos recorridos y en el de acciones en lote.
- Al abrir un diálogo, el foco va al primer control: el campo "Motivo" o el botón "Cancelar" en las confirmaciones.
- Tab queda encerrado dentro del modal.
- Al confirmar un pedido, el foco va al título "¡Pedido confirmado!".
- La selección en lote se anuncia ("2 seleccionados", `aria-live`).
- Los errores de formulario quedan en `aria-invalid` y `aria-describedby`, y se anuncian al llevar el foco al primer campo con error.
- Los errores generales usan `role="alert"`: login, carrito y diálogos.
- Títulos: cada pantalla tiene un solo `h1` y no se saltean niveles (`h1` → `h2` → `h3`). El panel y el consolidado usan un `h1` chico ("Panel de pedidos"), que igual es el primero.

### Contraste medido

Todas las combinaciones superan 4.5:1.

| Elemento | Contraste |
|---|---|
| Estado "Confirmado" | 7.05:1 |
| Estados "Entregado" y "Disponible" | 7.23:1 |
| Estado "Cancelado" | 9.45:1 |
| Estados "En preparación", "Despachado" y "No entregado"; categorías | 10.36:1 |
| Etiqueta "Sin stock" | 6.84:1 |
| `text-slate-500` sobre blanco (textos secundarios) | 4.76:1 |
| `text-slate-600` sobre blanco / sobre `slate-50` | 7.58:1 / 7.25:1 |

No hay textos `slate-400` ni más claros.

## Tests automáticos de accesibilidad

[`src/test/axe.ts`](../frontend/src/test/axe.ts) exporta `esperarSinViolaciones()`. Corre
axe-core con las mismas reglas que el recorrido en el navegador, salvo dos:

- `color-contrast`: jsdom no calcula los colores, así que el contraste se mide en el navegador;
- `region`: un componente suelto no está dentro de los landmarks de la app.

Si un test falla, muestra la regla y cada elemento afectado.

| Test | Qué cubre |
|---|---|
| [`components/ui/__tests__/accesibilidad.test.tsx`](../frontend/src/components/ui/__tests__/accesibilidad.test.tsx) | Modal con un formulario y errores (`Campo`, `AlertaError`), `DialogoConfirmacion` con error, `Pestanas` antes y después de cambiar, todas las variantes de `Button` y las etiquetas de todos los estados del pedido |
| [`auth.test.tsx`](../frontend/src/features/auth/__tests__/auth.test.tsx) | Login vacío, con errores de validación y con credenciales incorrectas |
| [`CatalogoPage.test.tsx`](../frontend/src/features/catalogo/__tests__/CatalogoPage.test.tsx) | Catálogo del CLIENTE: grilla, con productos en el carrito y sin resultados. Catálogo del ADMIN, con el selector de lista |
| [`CarritoPage.test.tsx`](../frontend/src/features/carrito/__tests__/CarritoPage.test.tsx) | Carrito con productos, con una cantidad inválida y vacío |
| [`PanelPage.test.tsx`](../frontend/src/features/panel/__tests__/PanelPage.test.tsx) | Tabla del panel, selección en lote y diálogo de confirmación |
| [`DetallePedido.test.tsx`](../frontend/src/features/pedidos/__tests__/DetallePedido.test.tsx) | Detalle confirmado y entregado, con historial |
| [`DetallePedidoPage.test.tsx`](../frontend/src/features/pedidos/__tests__/DetallePedidoPage.test.tsx) | Diálogo de cancelar, abierto y con el error del motivo obligatorio |

## Rendimiento: carga diferida de las pantallas

Las pantallas de cada sección y las de detalle se descargan recién al entrar a su ruta, con
`React.lazy`:

- helper `diferida()` en [`routes/cargaDiferida.ts`](../frontend/src/routes/cargaDiferida.ts);
- secciones en [`navegacion.ts`](../frontend/src/routes/navegacion.ts);
- detalle, confirmación, modificar, nuevo pedido y consolidado en [`router.tsx`](../frontend/src/routes/router.tsx).

El login y el inicio quedan en el bundle inicial, porque son lo primero que se ve. Mientras
se descarga una pantalla, [`LayoutPrivado`](../frontend/src/routes/LayoutPrivado.tsx) deja
el menú visible y muestra "Cargando…" con `role="status"`.

| `vite build` | JS inicial | gzip | Chunks |
|---|---|---|---|
| Antes | 763.27 kB | 221.78 kB | 1 |
| Después | 590.45 kB | 186.09 kB | 1 inicial + 1 por pantalla (de 1 a 19 kB) y piezas compartidas |

El JS inicial bajó 173 kB (−23 %), o 36 kB gzip (−16 %). La mayor parte de lo que queda es
React, React Router, TanStack Query, React Hook Form, Zod y axios. Lo usan el login y la
recuperación de sesión, así que no se puede diferir sin cambiar cómo funcionan.

## Pendientes

- **Botón × de los avisos (sonner):** mide 20×20 px. Es de la biblioteca y va en la
  esquina del aviso: agrandarlo taparía el texto. Cumple el mínimo de WCAG 2.2 AA
  (2.5.8): es un control secundario y el aviso también se cierra solo o
  deslizándolo. No cumple los 44 px que pide el issue. Se puede resolver con un aviso propio o
  con estilos de sonner para el celular.
- **Lectores de pantalla reales:** el recorrido verificó roles, nombres, `aria-live` y
  foco, pero no se probó con NVDA, JAWS, VoiceOver o TalkBack. Conviene una pasada con
  VoiceOver en iPhone, que es lo que usan los clientes en la calle.
- **Zoom al 200 % y reflow a 320 px:** a 375 px no hay scroll horizontal, pero no se midió
  320 px ni el zoom del navegador.
- **Movimiento reducido:** los spinners no respetan `prefers-reduced-motion`.
- **Recorrido en el CI:** los scripts de Playwright de esta revisión (recorrido, estados y
  teclado) no están en el repo. Lo que queda automatizado son los tests con axe de Vitest.
  Llevar el recorrido al CI pide levantar backend, base y datos demo en GitHub Actions.
- **Impresión del consolidado:** no se revisó con axe, porque es una hoja de impresión y
  no una pantalla.
