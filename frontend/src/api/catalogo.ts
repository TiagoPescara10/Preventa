import type { Paginado } from '../types/api'
import type { CategoriaResumen, ItemCatalogo, ListaDelCatalogo } from '../types/catalogo'
import { api } from './client'

/**
 * Catálogo para armar pedidos (/api/v1/catalogo/). Lo ven los tres roles: el CLIENTE
 * siempre con la lista de su comercio (el backend ignora `lista`); ADMIN y OPERADOR
 * eligen la lista y la tienen que mandar.
 */

export interface FiltrosCatalogo {
  /** Obligatoria para ADMIN y OPERADOR; el CLIENTE no la manda. */
  lista?: number
  /** Busca en nombre o código. */
  search?: string
  categoria?: number
  /** true: solo productos con stock disponible. */
  con_stock?: boolean
  page?: number
}

const RUTA = '/catalogo/'

/** GET /catalogo/: productos activos con precio en la lista, paginado de a 20. */
export async function listarCatalogo(
  filtros: FiltrosCatalogo = {},
): Promise<Paginado<ItemCatalogo>> {
  const params: Record<string, string | number | boolean> = {}
  if (filtros.lista) params.lista = filtros.lista
  if (filtros.search?.trim()) params.search = filtros.search.trim()
  if (filtros.categoria) params.categoria = filtros.categoria
  if (filtros.con_stock) params.con_stock = true
  if (filtros.page && filtros.page > 1) params.page = filtros.page
  const { data } = await api.get<Paginado<ItemCatalogo>>(RUTA, { params })
  return data
}

/** GET /catalogo/categorias/: categorías con al menos un producto visible en la lista. */
export async function listarCategoriasCatalogo(lista?: number): Promise<CategoriaResumen[]> {
  const { data } = await api.get<CategoriaResumen[]>(`${RUTA}categorias/`, {
    params: lista ? { lista } : {},
  })
  return data
}

/** GET /catalogo/listas/: listas para elegir (solo ADMIN y OPERADOR). */
export async function listarListasCatalogo(): Promise<ListaDelCatalogo[]> {
  const { data } = await api.get<ListaDelCatalogo[]>(`${RUTA}listas/`)
  return data
}
