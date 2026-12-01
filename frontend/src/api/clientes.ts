import type { Paginado } from '../types/api'
import type { Cliente } from '../types/cliente'
import { api } from './client'

/**
 * Clientes / comercios (/api/v1/clientes/). ADMIN escribe; OPERADOR solo lee; un CLIENTE
 * solo ve el detalle de su comercio (uno ajeno da 404, RN-12). Sin DELETE (RN-09).
 */

export interface FiltrosClientes {
  /** Busca en razón social, nombre de fantasía o CUIT (con o sin guiones). */
  search?: string
  zona?: number
  lista_precios?: number
  activo?: boolean
  page?: number
}

export interface DatosCliente {
  razon_social: string
  nombre_fantasia: string
  /** Con o sin guiones; el backend lo guarda como XX-XXXXXXXX-X. */
  cuit: string
  direccion: string
  localidad: string
  telefono: string
  /** Id de la zona. Tiene que estar activa (RN-09). */
  zona: number
  /** Id de la lista de precios. Tiene que estar activa (RN-09). */
  lista_precios: number
}

const RUTA = '/clientes/'

/** GET /clientes/: listado paginado (20 por página), ordenado por nombre de fantasía. */
export async function listarClientes(filtros: FiltrosClientes = {}): Promise<Paginado<Cliente>> {
  const params: Record<string, string | number | boolean> = {}
  if (filtros.search?.trim()) params.search = filtros.search.trim()
  if (filtros.zona) params.zona = filtros.zona
  if (filtros.lista_precios) params.lista_precios = filtros.lista_precios
  if (filtros.activo !== undefined) params.activo = filtros.activo
  if (filtros.page && filtros.page > 1) params.page = filtros.page

  const { data } = await api.get<Paginado<Cliente>>(RUTA, { params })
  return data
}

/** GET /clientes/{id}/: un comercio (ADMIN y OPERADOR, o el CLIENTE el suyo). */
export async function obtenerCliente(id: number): Promise<Cliente> {
  const { data } = await api.get<Cliente>(`${RUTA}${id}/`)
  return data
}

export async function crearCliente(datos: DatosCliente): Promise<Cliente> {
  const { data } = await api.post<Cliente>(RUTA, datos)
  return data
}

/** PATCH /clientes/{id}/: solo cambia los campos enviados. */
export async function editarCliente(id: number, datos: Partial<DatosCliente>): Promise<Cliente> {
  const { data } = await api.patch<Cliente>(`${RUTA}${id}/`, datos)
  return data
}

export async function desactivarCliente(id: number): Promise<Cliente> {
  const { data } = await api.post<Cliente>(`${RUTA}${id}/desactivar/`)
  return data
}

/** Si la zona del cliente está inactiva responde 409 con código RN-09. */
export async function activarCliente(id: number): Promise<Cliente> {
  const { data } = await api.post<Cliente>(`${RUTA}${id}/activar/`)
  return data
}
