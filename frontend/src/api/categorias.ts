import type { Categoria } from '../types/catalogo'
import { api } from './client'

/**
 * Categorías de productos (/api/v1/categorias/). Leen ADMIN y OPERADOR; solo ADMIN
 * modifica. El listado no está paginado. No hay DELETE: se desactivan (RN-09).
 */

export interface FiltrosCategorias {
  activo?: boolean
}

export interface DatosCategoria {
  nombre: string
}

const RUTA = '/categorias/'

/** GET /categorias/: todas las categorías ordenadas por nombre. */
export async function listarCategorias(filtros: FiltrosCategorias = {}): Promise<Categoria[]> {
  const params: Record<string, boolean> = {}
  if (filtros.activo !== undefined) params.activo = filtros.activo
  const { data } = await api.get<Categoria[]>(RUTA, { params })
  return data
}

export async function crearCategoria(datos: DatosCategoria): Promise<Categoria> {
  const { data } = await api.post<Categoria>(RUTA, datos)
  return data
}

/** PATCH /categorias/{id}/: solo cambia los campos enviados. */
export async function editarCategoria(
  id: number,
  datos: Partial<DatosCategoria>,
): Promise<Categoria> {
  const { data } = await api.patch<Categoria>(`${RUTA}${id}/`, datos)
  return data
}

/** Baja lógica. Si la categoría tiene productos activos responde 409 con código RN-09. */
export async function desactivarCategoria(id: number): Promise<Categoria> {
  const { data } = await api.post<Categoria>(`${RUTA}${id}/desactivar/`)
  return data
}

export async function activarCategoria(id: number): Promise<Categoria> {
  const { data } = await api.post<Categoria>(`${RUTA}${id}/activar/`)
  return data
}
