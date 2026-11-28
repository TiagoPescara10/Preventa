import { createContext } from 'react'

import type { Rol, Usuario } from '../../types/usuario'

/** Por qué no hay usuario: nunca inició sesión, cerró sesión o la sesión expiró. */
export type MotivoSinSesion = 'sin-sesion' | 'logout' | 'expirada'

export interface AuthContextValue {
  /** Usuario actual (de /me o del login), o null si no hay sesión. */
  usuario: Usuario | null
  /** true mientras se intenta recuperar la sesión al abrir la app. */
  cargando: boolean
  motivoSinSesion: MotivoSinSesion
  login: (email: string, password: string) => Promise<Usuario>
  logout: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

/** Pantalla de inicio de cada rol. */
export function inicioPorRol(rol: Rol): string {
  return rol === 'CLIENTE' ? '/catalogo' : '/panel'
}
