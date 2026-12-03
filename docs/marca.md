# Marca de Preventa

Preventa es un producto de **PB DevHouse**, de la misma familia que **Contrata** (gestor de
contratos). El logo sigue el estilo del de Contrata para que se note que son productos
hermanos (issue #148).

## El estilo de la familia (logo de Contrata)

- **Ícono:** emblema circular formado por dos arcos en medialuna, gruesos en el medio y
  en punta en los extremos. El izquierdo va de azul marino a petróleo y el derecho es
  dorado. El aro queda abierto arriba, por donde sobresale el objeto principal (en
  Contrata, un documento). El motivo central combina marino, petróleo y dorado, y lleva un
  tilde.
- **Tipografía:** el nombre en mayúsculas, con una sans geométrica muy gruesa, en azul
  marino. Debajo va una bajada en mayúsculas, de peso medio y con letras espaciadas, entre
  dos filetes dorados finos.
- **Colores:** azul marino, petróleo y dorado sobre fondo blanco.

## El logo de Preventa

- **Ícono:** el mismo aro de dos medialunas, con un **paquete** (una caja en perspectiva)
  que sobresale por la abertura de arriba, como el documento de Contrata. La tapa es
  dorada, con la cinta de embalar, y las caras son marino y petróleo. En la cara derecha
  lleva un tilde blanco: el pedido confirmado.
- **Nombre:** «PREVENTA» en Montserrat ExtraBold (800), en marino.
- **Bajada:** «PEDIDOS MAYORISTAS» en Montserrat Medium (500), espaciada, entre filetes
  dorados.

El texto está convertido a trazos: el logo se ve igual aunque Montserrat no esté instalada.

### Archivos

| Archivo | Uso |
|---|---|
| `frontend/src/assets/marca/preventa-logo.svg` | Completo, vertical (ícono, nombre y bajada). Login. |
| `frontend/src/assets/marca/preventa-logo-horizontal.svg` | Ícono y nombre en una línea. Encabezado desde 640 px. |
| `frontend/src/assets/marca/preventa-icono.svg` | Solo el ícono. Encabezado en celular. |
| `frontend/public/favicon.svg` | Ícono simplificado para 16 y 32 px: sin cinta, tilde ni filetes, y con arcos más gruesos. |
| `frontend/public/favicon-32.png` | Respaldo en PNG del favicon (32 × 32, fondo transparente). |
| `frontend/public/apple-touch-icon.png` | Ícono completo para iOS (180 × 180, fondo blanco). |
| `frontend/scripts/generar_logo.py` | Genera los SVG. Instrucciones en el encabezado del script. |

Los PNG se generan con Chrome sin interfaz, a partir de los SVG: `favicon.svg` a 32 px, y
`preventa-icono.svg` a 144 px con 18 px de margen blanco para el ícono de iOS.

## Colores

| Nombre | Hex | Clase de Tailwind | Uso |
|---|---|---|---|
| Marino | `#12294b` | `marca-marino` | Nombre, títulos, botón primario y elementos seleccionados. Contraste 13,9:1 sobre `slate-50`; texto blanco sobre marino, 14,5:1. |
| Marino claro | `#234a80` | `marca-marino-hover` | Hover del botón primario. Texto blanco, 8,9:1. |
| Petróleo | `#1a6f87` | `marca-petroleo` | Degradé del arco y cara del paquete. |
| Dorado | `#d4b064` | — | Arco derecho y tapa del paquete (solo en el logo). |
| Dorado oscuro | `#b08f4f` | `marca-dorado` | Filetes, cinta y el borde de la tarjeta del login. **Solo decorativo**: sobre blanco da 3,0:1, que no alcanza para texto. |

Los colores con clase están definidos en `@theme`, en `frontend/src/index.css`.

## Uso en la app

- **Login:**
  - En celular y tablet, todo en una columna: el logo completo (160 px de ancho, 208 px
    desde 640 px), el título (`h1`) y la bajada, el formulario (con su `h2` «Iniciar
    sesión») y al pie «Un producto de PB DevHouse».
  - En escritorio (desde 1024 px), dos columnas: a la izquierda, sobre blanco, el logo
    (288 px), el título, la bajada y al pie la firma de PB DevHouse; a la derecha, el
    formulario. En el DOM la marca va antes que el formulario, así el orden de lectura es el
    mismo en todos los tamaños.
- **Encabezado:** en celular, solo el ícono (36 px), para dejar lugar al carrito y a
  «Cerrar sesión». Desde 640 px, el logo horizontal (32 px de alto).
- **Marino en la interfaz** (`frontend/src/components/ui/estilos.ts`):
  - `estiloPrimario`: el botón primario (`Button`) y los links que se ven como botón
    primario.
  - `estiloSeleccionado`: el ítem activo del menú, los chips de filtro elegidos y la barra
    de acciones en lote del panel.
  - El único `slate-900` que queda es el fondo semitransparente del modal. Un test lo
    controla.
- **Foco por teclado:**
  - Sobre fondo claro (`focoMarino`): anillo marino de 2 px, separado del control por 2 px
    de blanco. Contra el fondo da 13,9:1, y también se ve en un ítem o chip marino.
  - Sobre la barra marina (`focoSobreMarino`, o `Button` con `sobreFondoOscuro`): anillo
    blanco con margen marino, 14,5:1. El borde de «Quitar selección» (blanco al 60 %) da
    6,2:1 contra la barra.
- **Accesibilidad:** cada `<img>` del logo tiene `alt="Preventa"`. El login reserva el
  lugar del logo con `width` y `height`, así la página no salta mientras carga. axe-core,
  corrido en Chrome a 320, 375, 768, 1024 y 1366 px, no encuentra violaciones (contraste
  incluido), y no hay scroll horizontal.
