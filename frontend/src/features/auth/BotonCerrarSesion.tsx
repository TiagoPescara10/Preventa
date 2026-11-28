import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { useAuth } from '../../hooks/useAuth'

export function BotonCerrarSesion() {
  const { logout } = useAuth()
  const [saliendo, setSaliendo] = useState(false)

  async function cerrarSesion() {
    setSaliendo(true)
    try {
      await logout()
    } finally {
      setSaliendo(false)
    }
  }

  return (
    <Button onClick={cerrarSesion} disabled={saliendo}>
      {saliendo ? 'Cerrando sesión…' : 'Cerrar sesión'}
    </Button>
  )
}
