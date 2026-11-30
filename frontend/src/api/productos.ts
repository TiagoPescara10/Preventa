import type { Paginado } from '../types/api'
import type { Producto } from '../types/catalogo'
import { api } from './client'

/**
 * Productos (/api/v1/productos/). ADMIN hace el ABM; OPERADOR solo lee, pero puede
 * actualizar el stock. Sin DELETE: se desactivan (RN-09).
 */

export interface FiltrosProductos {
  /** Busca en nombre o código. */
  search?: string
  categoria?: number
  activo?: boolean
  page?: number
}

export interface DatosProducto {
  codigo: string
  nombre: string
  presentacion: string
  /** Id de la categoría. Tiene que estar activa (RN-09). */
  categoria: number
}

/** Alta: además de los datos, el stock inicial (si no se manda, arranca en 0). */
export interface DatosCrearProducto extends DatosProducto {
  stock_disponible?: number
}

const RUTA = '/productos/'

/** GET /productos/: listado paginado (20 por página), ordenado por nombre. */
export async function listarProductos(filtros: FiltrosProductos = {}): Promise<Paginado<Producto>> {
  const params: Record<string, string | number | boolean> = {}
  if (filtros.search?.trim()) params.search = filtros.search.trim()
  if (filtros.categoria) params.categoria = filtros.categoria
  if (filtros.activo !== undefined) params.activo = filtros.activo
  if (filtros.page && filtros.page > 1) params.page = filtros.page

  const { data } = await api.get<Paginado<Producto>>(RUTA, { params })
  return data
}

export async function crearProducto(datos: DatosCrearProducto): Promise<Producto> {
  const { data } = await api.post<Producto>(RUTA, datos)
  return data
}

/** PATCH /productos/{id}/: solo cambia los campos enviados. El stock no se edita acá. */
export async function editarProducto(id: number, datos: Partial<DatosProducto>): Promise<Producto> {
  const { data } = await api.patch<Producto>(`${RUTA}${id}/`, datos)
  return data
}

/** POST /productos/{id}/stock/: fija el stock disponible (entero >= 0). ADMIN y OPERADOR. */
export async function actualizarStock(id: number, stockDisponible: number): Promise<Producto> {
  const { data } = await api.post<Producto>(`${RUTA}${id}/stock/`, {
    stock_disponible: stockDisponible,
  })
  return data
}

export async function desactivarProducto(id: number): Promise<Producto> {
  const { data } = await api.post<Producto>(`${RUTA}${id}/desactivar/`)
  return data
}

/** Si la categoría del producto está inactiva responde 409 con código RN-09. */
export async function activarProducto(id: number): Promise<Producto> {
  const { data } = await api.post<Producto>(`${RUTA}${id}/activar/`)
  return data
}
