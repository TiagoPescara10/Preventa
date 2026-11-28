import type { Usuario } from '../types/usuario'

interface AuthState {
  usuario: Usuario | null
}

/**
 * Placeholder: la sesión real (login, refresh, logout) se implementa en un sprint posterior.
 */
export function useAuth(): AuthState {
  return { usuario: null }
}
