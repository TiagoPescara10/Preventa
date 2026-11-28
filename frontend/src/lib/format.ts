const moneda = new Intl.NumberFormat('es-AR', { style: 'currency', currency: 'ARS' })

/** Formatea un monto en pesos argentinos, por ejemplo 38500 -> "$ 38.500,00". */
export function formatearMoneda(monto: number | string): string {
  return moneda.format(Number(monto))
}

const fecha = new Intl.DateTimeFormat('es-AR', {
  timeZone: 'America/Argentina/Cordoba',
  weekday: 'long',
  day: 'numeric',
  month: 'long',
})

/**
 * Formatea una fecha ISO (YYYY-MM-DD) en hora de Córdoba,
 * por ejemplo "martes, 1 de diciembre".
 */
export function formatearFecha(iso: string): string {
  return fecha.format(new Date(`${iso}T12:00:00-03:00`))
}
