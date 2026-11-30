/** Día de reparto: 0 = lunes ... 5 = sábado (igual que el backend y date.weekday() de Python). */
export type DiaSemana = 0 | 1 | 2 | 3 | 4 | 5

/** Zona de reparto tal como la devuelve /api/v1/zonas/. */
export interface Zona {
  id: number
  nombre: string
  /** Ordenados, sin repetidos y con al menos un día. */
  dias_reparto: DiaSemana[]
  /** "HH:MM:SS". */
  hora_corte: string
  /** Decimal como texto, por ejemplo "150000.00". */
  monto_minimo: string
  activo: boolean
  creado_en: string
  actualizado_en: string
}
