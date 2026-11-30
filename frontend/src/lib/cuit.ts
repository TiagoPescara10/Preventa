/**
 * Validador de CUIT: la misma regla que backend/core/validators.py.
 * Acepta 11 dígitos con o sin guiones (XX-XXXXXXXX-X) y controla el dígito verificador.
 */

const PESOS = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
const FORMATO = /^(\d{2})-?(\d{8})-?(\d)$/

export const MENSAJES_CUIT = {
  formato: 'El CUIT debe tener 11 dígitos, con o sin guiones (XX-XXXXXXXX-X).',
  verificador: 'El CUIT no es válido: el dígito verificador no coincide.',
} as const

export type ErrorCuit = keyof typeof MENSAJES_CUIT

/**
 * Dígito verificador (módulo 11) de los primeros 10 dígitos. null si el resultado es 10:
 * ningún CUIT válido termina así.
 */
export function digitoVerificadorCuit(primerosDiez: string): number | null {
  const suma = [...primerosDiez].reduce((total, d, i) => total + Number(d) * PESOS[i], 0)
  const resto = 11 - (suma % 11)
  if (resto === 11) return 0
  if (resto === 10) return null
  return resto
}

/** Valida un CUIT y lo devuelve normalizado (XX-XXXXXXXX-X), o el tipo de error. */
export function analizarCuit(
  valor: string,
): { valido: true; cuit: string } | { valido: false; error: ErrorCuit } {
  const coincidencia = FORMATO.exec(valor.trim())
  if (!coincidencia) return { valido: false, error: 'formato' }
  const [, prefijo, numero, verificador] = coincidencia
  if (digitoVerificadorCuit(prefijo + numero) !== Number(verificador)) {
    return { valido: false, error: 'verificador' }
  }
  return { valido: true, cuit: `${prefijo}-${numero}-${verificador}` }
}

/** CUIT normalizado (XX-XXXXXXXX-X). Si no es válido, devuelve el texto sin cambios. */
export function normalizarCuit(valor: string): string {
  const resultado = analizarCuit(valor)
  return resultado.valido ? resultado.cuit : valor
}
