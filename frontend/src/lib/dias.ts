import type { DiaSemana } from '../types/zona'

/** Días de reparto posibles, de lunes a sábado, con el número que usa el backend. */
export const DIAS_REPARTO: readonly { valor: DiaSemana; nombre: string; abreviatura: string }[] = [
  { valor: 0, nombre: 'Lunes', abreviatura: 'Lun' },
  { valor: 1, nombre: 'Martes', abreviatura: 'Mar' },
  { valor: 2, nombre: 'Miércoles', abreviatura: 'Mié' },
  { valor: 3, nombre: 'Jueves', abreviatura: 'Jue' },
  { valor: 4, nombre: 'Viernes', abreviatura: 'Vie' },
  { valor: 5, nombre: 'Sábado', abreviatura: 'Sáb' },
]

function ordenados(dias: readonly DiaSemana[]) {
  return DIAS_REPARTO.filter((d) => dias.includes(d.valor))
}

/** Días abreviados en orden de la semana, por ejemplo [4, 1] -> "Mar, Vie". */
export function abreviarDias(dias: readonly DiaSemana[]): string {
  return ordenados(dias)
    .map((d) => d.abreviatura)
    .join(', ')
}

/** Días completos, para lectores de pantalla: [1, 4] -> "Martes, Viernes". */
export function nombrarDias(dias: readonly DiaSemana[]): string {
  return ordenados(dias)
    .map((d) => d.nombre)
    .join(', ')
}

/** "18:00:00" -> "18:00". */
export function formatearHora(hora: string): string {
  return hora.slice(0, 5)
}
