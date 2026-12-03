/**
 * Botón primario (y los links que se ven como botón primario): el marino de la marca.
 * Texto blanco con 14,5:1 (8,9:1 en hover). El anillo de foco es marino, con un margen
 * blanco (ring-offset) que lo separa del botón: así se ve sobre el fondo y no se confunde
 * con el relleno.
 */
export const colorPrimario = 'bg-marca-marino text-white hover:bg-marca-marino-hover'

/** Anillo de foco marino con margen blanco: para controles sobre fondo claro. */
export const focoMarino =
  'focus-visible:ring-2 focus-visible:ring-marca-marino focus-visible:ring-offset-2 ' +
  'focus-visible:outline-none'

/**
 * Anillo de foco blanco con margen marino: para controles sobre una superficie marina
 * (por ejemplo, la barra de acciones en lote). Blanco sobre marino da 14,5:1.
 */
export const focoSobreMarino =
  'focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 ' +
  'focus-visible:ring-offset-marca-marino focus-visible:outline-none'

export const estiloPrimario = `${colorPrimario} ${focoMarino}`

/**
 * Elemento seleccionado (ítem activo del menú, chip de filtro elegido): el marino de la
 * marca con texto blanco, 14,5:1.
 */
export const estiloSeleccionado = 'bg-marca-marino text-white'

/**
 * Fila de chips de filtro. En el celular se desliza de costado (overflow-x-auto); desde sm
 * los chips se acomodan en varias líneas.
 *
 * overflow-x-auto también recorta lo que sobresale arriba y abajo. El anillo de foco de
 * los chips (focoMarino) sobresale 4 px: 2 de margen blanco y 2 de anillo. Por eso la fila
 * tiene 4 px de padding alrededor (py-1, y px-1 desde sm), compensados con márgenes
 * negativos para que los chips no se muevan de lugar.
 */
export const filaChips =
  '-mx-4 -mt-1 flex gap-2 overflow-x-auto px-4 py-1 sm:-mx-1 sm:flex-wrap sm:px-1'

/** Estilo común de inputs y selects de formulario. */
export const estiloControl =
  // min-h-11: 44 px de alto en el celular; desde sm, la altura natural.
  'block min-h-11 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-base shadow-sm sm:min-h-0 ' +
  'focus:border-slate-900 focus:ring-2 focus:ring-slate-900/20 focus:outline-none ' +
  'disabled:bg-slate-100 disabled:text-slate-500 ' +
  'aria-invalid:border-red-600 aria-invalid:focus:ring-red-600/20'
