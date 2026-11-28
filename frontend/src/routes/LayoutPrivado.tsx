import { Outlet } from 'react-router'

import { BotonCerrarSesion } from '../features/auth/BotonCerrarSesion'
import { useAuth } from '../hooks/useAuth'

/** Encabezado mínimo de las pantallas con sesión. El layout completo llega con la #22. */
export function LayoutPrivado() {
  const { usuario } = useAuth()

  return (
    <>
      {usuario && (
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-3 sm:px-6">
          <p className="text-sm text-slate-700">
            <span className="font-medium text-slate-900">{usuario.nombre}</span>
            <span className="text-slate-500"> · {usuario.email}</span>
          </p>
          <BotonCerrarSesion />
        </header>
      )}
      <Outlet />
    </>
  )
}
