import { createContext } from 'react'

import type { Usuario, UsuarioAdmin } from '../../types/usuario'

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
  /**
   * Actualiza los datos del usuario de la sesión (por ejemplo, cuando se edita a sí mismo
   * desde Usuarios). Ignora cualquier usuario que no sea el de la sesión.
   */
  actualizarUsuario: (datos: Usuario | UsuarioAdmin) => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
