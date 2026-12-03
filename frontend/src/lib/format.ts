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

const diaYHora = new Intl.DateTimeFormat('es-AR', {
  timeZone: 'America/Argentina/Cordoba',
  weekday: 'long',
  day: 'numeric',
  month: 'long',
  hour: '2-digit',
  minute: '2-digit',
  hourCycle: 'h23',
})

/**
 * Formatea una fecha y hora ISO en hora de Córdoba,
 * por ejemplo "lunes, 7 de diciembre a las 18:00". Sirve para el horario de corte.
 */
export function formatearFechaHora(iso: string): string {
  const partes = Object.fromEntries(
    diaYHora.formatToParts(new Date(iso)).map((p) => [p.type, p.value]),
  )
  return `${partes.weekday}, ${partes.day} de ${partes.month} a las ${partes.hour}:${partes.minute}`
}

const diaCorto = new Intl.DateTimeFormat('es-AR', {
  timeZone: 'America/Argentina/Cordoba',
  weekday: 'long',
  day: 'numeric',
  month: 'numeric',
})

/** Fecha ISO (YYYY-MM-DD) corta con el día de la semana, por ejemplo "jueves 3/12". */
export function formatearDiaCorto(iso: string): string {
  const partes = Object.fromEntries(
    diaCorto.formatToParts(new Date(`${iso}T12:00:00-03:00`)).map((p) => [p.type, p.value]),
  )
  return `${partes.weekday} ${partes.day}/${partes.month}`
}
