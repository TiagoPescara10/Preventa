import type { ReactNode } from 'react'
import { Navigate } from 'react-router'

import { useAuth } from '../hooks/useAuth'
import type { Rol } from '../types/usuario'

interface Props {
  roles: Rol[]
  children: ReactNode
}

/**
 * Muestra `children` solo a los usuarios que tienen alguno de los `roles`.
 * Esto solo oculta la interfaz: el backend controla los permisos en cada endpoint.
 * El manejo real de la sesión llega con el sprint de autenticación (useAuth es un placeholder).
 */
export function ProtectedRoute({ roles, children }: Props) {
  const { usuario } = useAuth()

  if (!usuario) return <Navigate to="/login" replace />
  if (!roles.includes(usuario.rol)) return <Navigate to="/login" replace />

  return children
}
