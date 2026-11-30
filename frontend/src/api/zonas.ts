import type { DiaSemana, Zona } from '../types/zona'
import { api } from './client'

/**
 * Zonas de reparto (/api/v1/zonas/). Leen ADMIN y OPERADOR; solo ADMIN modifica.
 * El listado no está paginado (son pocas zonas). No hay DELETE: se desactivan (RN-09).
 */

export interface FiltrosZonas {
  activo?: boolean
}

export interface DatosZona {
  nombre: string
  dias_reparto: DiaSemana[]
  /** "HH:MM". */
  hora_corte: string
  /** Decimal como texto con punto, por ejemplo "150000.00". */
  monto_minimo: string
}

const RUTA = '/zonas/'

/** GET /zonas/: todas las zonas ordenadas por nombre. */
export async function listarZonas(filtros: FiltrosZonas = {}): Promise<Zona[]> {
  const params: Record<string, boolean> = {}
  if (filtros.activo !== undefined) params.activo = filtros.activo
  const { data } = await api.get<Zona[]>(RUTA, { params })
  return data
}

export async function crearZona(datos: DatosZona): Promise<Zona> {
  const { data } = await api.post<Zona>(RUTA, datos)
  return data
}

/** PATCH /zonas/{id}/: solo cambia los campos enviados. */
export async function editarZona(id: number, datos: Partial<DatosZona>): Promise<Zona> {
  const { data } = await api.patch<Zona>(`${RUTA}${id}/`, datos)
  return data
}

/** Baja lógica. Si la zona tiene clientes activos responde 409 con código RN-09. */
export async function desactivarZona(id: number): Promise<Zona> {
  const { data } = await api.post<Zona>(`${RUTA}${id}/desactivar/`)
  return data
}

export async function activarZona(id: number): Promise<Zona> {
  const { data } = await api.post<Zona>(`${RUTA}${id}/activar/`)
  return data
}
