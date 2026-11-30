import type { Paginado } from '../types/api'
import type { Rol, UsuarioAdmin } from '../types/usuario'
import { api } from './client'

/** Gestión de usuarios (/api/v1/usuarios/). Solo ADMIN. */

export interface FiltrosUsuarios {
  /** Busca en email o nombre, sin distinguir mayúsculas. */
  search?: string
  rol?: Rol
  activo?: boolean
  page?: number
}

export interface DatosCrearUsuario {
  email: string
  nombre: string
  rol: Rol
  /** Id del comercio: obligatorio si el rol es CLIENTE; null para los demás. */
  cliente: number | null
  password: string
}

/** El email no se edita; la contraseña tampoco se cambia desde acá. */
export interface DatosEditarUsuario {
  nombre?: string
  rol?: Rol
  /** Si pasa de CLIENTE a otro rol sin mandarlo, el backend lo desvincula solo. */
  cliente?: number | null
}

const RUTA = '/usuarios/'

/** GET /usuarios/: listado paginado (20 por página), ordenado por email. */
export async function listarUsuarios(
  filtros: FiltrosUsuarios = {},
): Promise<Paginado<UsuarioAdmin>> {
  const params: Record<string, string | number | boolean> = {}
  if (filtros.search?.trim()) params.search = filtros.search.trim()
  if (filtros.rol) params.rol = filtros.rol
  if (filtros.activo !== undefined) params.activo = filtros.activo
  if (filtros.page && filtros.page > 1) params.page = filtros.page

  const { data } = await api.get<Paginado<UsuarioAdmin>>(RUTA, { params })
  return data
}

export async function crearUsuario(datos: DatosCrearUsuario): Promise<UsuarioAdmin> {
  const { data } = await api.post<UsuarioAdmin>(RUTA, datos)
  return data
}

/** PATCH /usuarios/{id}/. Un administrador no puede quitarse su propio rol ADMIN (RN-15, 409). */
export async function editarUsuario(id: number, datos: DatosEditarUsuario): Promise<UsuarioAdmin> {
  const { data } = await api.patch<UsuarioAdmin>(`${RUTA}${id}/`, datos)
  return data
}

/** Baja lógica (RN-09). Un administrador no puede desactivarse a sí mismo (RN-15, 409). */
export async function desactivarUsuario(id: number): Promise<UsuarioAdmin> {
  const { data } = await api.post<UsuarioAdmin>(`${RUTA}${id}/desactivar/`)
  return data
}

export async function activarUsuario(id: number): Promise<UsuarioAdmin> {
  const { data } = await api.post<UsuarioAdmin>(`${RUTA}${id}/activar/`)
  return data
}
