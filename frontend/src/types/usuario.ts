import type { ComercioResumen } from './cliente'

export type Rol = 'ADMIN' | 'OPERADOR' | 'CLIENTE'

/** Usuario de la sesión (login y /me). */
export interface Usuario {
  id: number
  email: string
  nombre: string
  rol: Rol
  /** Comercio del usuario si el rol es CLIENTE; null para ADMIN y OPERADOR. */
  comercio: ComercioResumen | null
}

/** Usuario tal como lo devuelven los endpoints de gestión (/usuarios/). */
export interface UsuarioAdmin extends Omit<Usuario, 'comercio'> {
  /** El mismo comercio que `comercio` de /me: obligatorio si el rol es CLIENTE. */
  cliente: ComercioResumen | null
  activo: boolean
  creado_en: string
  actualizado_en: string
}
