import { Navigate } from 'react-router'

import { PantallaCarga } from '../components/ui/PantallaCarga'
import { inicioPorRol } from '../features/auth/AuthContext'
import { useAuth } from '../hooks/useAuth'

/** `/` y rutas desconocidas: al inicio del rol si hay sesión, si no al login. */
export function Inicio() {
  const { usuario, cargando } = useAuth()
  if (cargando) return <PantallaCarga />
  return <Navigate to={usuario ? inicioPorRol(usuario.rol) : '/login'} replace />
}
