import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { PantallaCarga } from '../components/ui/PantallaCarga'
import { inicioPorRol } from '../features/auth/AuthContext'
import { useAuth } from '../hooks/useAuth'
import type { Rol } from '../types/usuario'

interface Props {
  roles: Rol[]
  children: ReactNode
}

/**
 * Muestra `children` solo a los usuarios que tienen alguno de los `roles`.
 * Esto solo oculta la interfaz: el backend controla los permisos en cada endpoint.
 *
 * - Sin sesión: va a /login recordando la ruta pedida, para volver después del login.
 *   Si el usuario cerró sesión a propósito, no se recuerda.
 * - Con otro rol: va a la pantalla de inicio de su rol.
 */
export function ProtectedRoute({ roles, children }: Props) {
  const { usuario, cargando, motivoSinSesion } = useAuth()
  const location = useLocation()

  if (cargando) return <PantallaCarga />
  if (!usuario) {
    const state = motivoSinSesion === 'logout' ? undefined : { desde: location }
    return <Navigate to="/login" replace state={state} />
  }
  if (!roles.includes(usuario.rol)) return <Navigate to={inicioPorRol(usuario.rol)} replace />

  return children
}
