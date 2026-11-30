import type { Paginado } from '../types/api'
import type { ListaPrecios, PrecioDeLista } from '../types/catalogo'
import { api } from './client'

/**
 * Listas de precios y sus precios (/api/v1/listas-precios/). Todo solo ADMIN.
 * No hay DELETE: las listas se desactivan (RN-09).
 */

export interface FiltrosListas {
  activo?: boolean
}

export interface DatosLista {
  nombre: string
}

export interface FiltrosPrecios {
  /** Busca en nombre o código del producto. */
  search?: string
  /** true: solo los productos con precio en la lista; false: solo los que no tienen. */
  con_precio?: boolean
  page?: number
}

/** Un cambio de la edición masiva. `precio` null quita el producto de la lista. */
export interface CambioPrecio {
  producto: number
  /** Decimal con punto, por ejemplo "38500.50". */
  precio: string | null
}

export interface PreciosGuardados {
  guardados: number
  quitados: number
}

const RUTA = '/listas-precios/'

/** GET /listas-precios/: todas las listas ordenadas por nombre (sin paginar). */
export async function listarListas(filtros: FiltrosListas = {}): Promise<ListaPrecios[]> {
  const params: Record<string, boolean> = {}
  if (filtros.activo !== undefined) params.activo = filtros.activo
  const { data } = await api.get<ListaPrecios[]>(RUTA, { params })
  return data
}

export async function obtenerLista(id: number): Promise<ListaPrecios> {
  const { data } = await api.get<ListaPrecios>(`${RUTA}${id}/`)
  return data
}

export async function crearLista(datos: DatosLista): Promise<ListaPrecios> {
  const { data } = await api.post<ListaPrecios>(RUTA, datos)
  return data
}

/** PATCH /listas-precios/{id}/: solo cambia los campos enviados. */
export async function editarLista(id: number, datos: Partial<DatosLista>): Promise<ListaPrecios> {
  const { data } = await api.patch<ListaPrecios>(`${RUTA}${id}/`, datos)
  return data
}

/** Baja lógica. Si la lista está asignada a clientes activos responde 409 con código RN-09. */
export async function desactivarLista(id: number): Promise<ListaPrecios> {
  const { data } = await api.post<ListaPrecios>(`${RUTA}${id}/desactivar/`)
  return data
}

export async function activarLista(id: number): Promise<ListaPrecios> {
  const { data } = await api.post<ListaPrecios>(`${RUTA}${id}/activar/`)
  return data
}

/**
 * GET /listas-precios/{id}/precios/: todos los productos con su precio en la lista
 * (null si no lo tienen), paginado de a 20.
 */
export async function listarPrecios(
  id: number,
  filtros: FiltrosPrecios = {},
): Promise<Paginado<PrecioDeLista>> {
  const params: Record<string, string | number | boolean> = {}
  if (filtros.search?.trim()) params.search = filtros.search.trim()
  if (filtros.con_precio !== undefined) params.con_precio = filtros.con_precio
  if (filtros.page && filtros.page > 1) params.page = filtros.page
  const { data } = await api.get<Paginado<PrecioDeLista>>(`${RUTA}${id}/precios/`, { params })
  return data
}

/**
 * PATCH /listas-precios/{id}/precios/: guarda varios precios en una sola transacción.
 * Si un cambio es inválido no se guarda ninguno, y el 400 trae los errores por
 * posición del cambio enviado: `{"precios": {"2": {"precio": ["..."]}}}`.
 */
export async function guardarPrecios(
  id: number,
  cambios: CambioPrecio[],
): Promise<PreciosGuardados> {
  const { data } = await api.patch<PreciosGuardados>(`${RUTA}${id}/precios/`, {
    precios: cambios,
  })
  return data
}
