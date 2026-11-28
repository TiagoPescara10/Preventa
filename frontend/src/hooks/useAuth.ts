import { use } from 'react'

import { AuthContext, type AuthContextValue } from '../features/auth/AuthContext'

/** Sesión actual: usuario, estado de carga, login y logout. Requiere <AuthProvider>. */
export function useAuth(): AuthContextValue {
  const contexto = use(AuthContext)
  if (!contexto) {
    throw new Error('useAuth se tiene que usar dentro de <AuthProvider>.')
  }
  return contexto
}
