import { AxiosError } from 'axios'

import type { CambioPrecio } from '../api/listasPrecios'

/** Mensajes de error del input de precio (el de mayor a 0 es igual al del backend). */
export const MENSAJES_PRECIO = {
  mayorACero: 'El precio tiene que ser mayor a 0.',
  invalido:
    'Ingresá un precio válido: punto para los miles y coma para los centavos (por ejemplo 38.500 o 38.500,50).',
} as const

export type ResultadoPrecio =
  { valido: true; precio: string | null } | { valido: false; error: string }

/** Hasta 10 dígitos enteros: el backend admite 12 dígitos con 2 decimales. */
const MAX_DIGITOS_ENTEROS = 10

/** Con separador de miles: 38.500 · 1.250.000 · 38.500,50 (grupos de 3 tras el primero). */
const CON_MILES = /^([1-9]\d{0,2}(?:\.\d{3})+)(?:,(\d{1,2}))?$/
/** Sin separador de miles, coma decimal: 38500 · 38500,5. */
const COMA_DECIMAL = /^(\d+)(?:,(\d{1,2}))?$/
/** Punto seguido de 1 o 2 dígitos es decimal: 38.5 · 38.50. */
const PUNTO_DECIMAL = /^(\d+)\.(\d{1,2})$/

/**
 * Lee lo que se escribió en el input de precio, con la convención argentina:
 * - punto seguido de exactamente 3 dígitos es separador de miles (38.500 = 38500,
 *   1.250.000 = 1250000);
 * - la coma es el decimal, con hasta 2 decimales (38.500,50 = 38500.50);
 * - un punto seguido de 1 o 2 dígitos se toma como decimal (38.5 = 38.50).
 * Cualquier otra combinación ("1234.567", "38,500", "1.25.000") es inválida, así no se
 * adivina. Vacío significa "sin precio": quita el producto de la lista.
 * Devuelve el precio como decimal con punto y 2 decimales ("38500.50"), como el backend.
 */
export function leerPrecio(texto: string): ResultadoPrecio {
  const valor = texto.trim()
  if (!valor) return { valido: true, precio: null }
  if (valor.startsWith('-')) return { valido: false, error: MENSAJES_PRECIO.mayorACero }

  const partes = CON_MILES.exec(valor) ?? COMA_DECIMAL.exec(valor) ?? PUNTO_DECIMAL.exec(valor)
  if (!partes) return { valido: false, error: MENSAJES_PRECIO.invalido }

  const entero = partes[1].replaceAll('.', '').replace(/^0+(?=\d)/, '')
  const decimales = (partes[2] ?? '').padEnd(2, '0')
  if (entero.length > MAX_DIGITOS_ENTEROS) {
    return { valido: false, error: MENSAJES_PRECIO.invalido }
  }
  if (/^0+$/.test(entero + decimales)) {
    return { valido: false, error: MENSAJES_PRECIO.mayorACero }
  }
  return { valido: true, precio: `${entero}.${decimales}` }
}

/**
 * Precio del backend ("38500.00" o null) como texto para el input, en formato
 * argentino ("38.500,00" o ""). Se arma sobre el texto, sin pasar por Number.
 */
export function precioParaInput(precio: string | null): string {
  if (precio === null) return ''
  const [entero, decimales = '00'] = precio.split('.')
  const conMiles = entero.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return `${conMiles},${decimales.padEnd(2, '0')}`
}

export interface FilaPrecio {
  productoId: number
  /** Precio guardado en la lista ("38500.00") o null si no está. */
  original: string | null
}

export interface ResumenCambios {
  /** Lo que hay que mandar al PATCH, en el orden de las filas. */
  cambios: CambioPrecio[]
  /** Productos cuyo texto no es un precio válido, con el mensaje. */
  invalidos: Record<number, string>
  /** Productos cuyo valor difiere del guardado (incluye los inválidos). */
  modificados: Set<number>
}

/**
 * Compara lo escrito con lo guardado. Un texto que representa el mismo precio
 * ("38500" contra "38500.00") no cuenta como cambio.
 */
export function resumirCambios(
  filas: readonly FilaPrecio[],
  textos: Readonly<Record<number, string>>,
): ResumenCambios {
  const cambios: CambioPrecio[] = []
  const invalidos: Record<number, string> = {}
  const modificados = new Set<number>()
  for (const { productoId, original } of filas) {
    const texto = textos[productoId]
    if (texto === undefined) continue
    const leido = leerPrecio(texto)
    if (!leido.valido) {
      invalidos[productoId] = leido.error
      modificados.add(productoId)
    } else if (leido.precio !== original) {
      cambios.push({ producto: productoId, precio: leido.precio })
      modificados.add(productoId)
    }
  }
  return { cambios, invalidos, modificados }
}

/**
 * Pasa el 400 de la edición masiva a errores por fila. El backend indica la posición
 * del cambio enviado (`{"precios": {"2": {"precio": ["..."]}}}`); con `enviados` se
 * traduce a id de producto. Si el error no viene por ítem devuelve null.
 */
export function erroresPorFila(
  error: unknown,
  enviados: readonly CambioPrecio[],
): Record<number, string> | null {
  if (!(error instanceof AxiosError) || error.response?.status !== 400) return null
  const porPosicion: unknown = (error.response.data as { precios?: unknown } | undefined)?.precios
  if (typeof porPosicion !== 'object' || porPosicion === null || Array.isArray(porPosicion)) {
    return null
  }
  const errores: Record<number, string> = {}
  for (const [posicion, detalle] of Object.entries(porPosicion)) {
    const cambio = enviados[Number(posicion)]
    if (!cambio || typeof detalle !== 'object' || detalle === null) continue
    const mensajes = Object.values(detalle)
      .flat()
      .filter((m) => typeof m === 'string')
    if (mensajes.length) errores[cambio.producto] = mensajes.join(' ')
  }
  return Object.keys(errores).length ? errores : null
}

/** "1 cambio sin guardar", "3 cambios sin guardar". */
export function textoCambios(cantidad: number): string {
  return cantidad === 1 ? '1 cambio sin guardar' : `${cantidad} cambios sin guardar`
}
