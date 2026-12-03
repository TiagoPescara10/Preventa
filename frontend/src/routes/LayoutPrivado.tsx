import { Suspense, useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'

import iconoPreventa from '../assets/marca/preventa-icono.svg'
import { estiloSeleccionado, focoMarino } from '../components/ui/estilos'
import logoHorizontal from '../assets/marca/preventa-logo-horizontal.svg'
import { BotonCerrarSesion } from '../features/auth/BotonCerrarSesion'
import { IndicadorCarrito } from '../features/carrito/IndicadorCarrito'
import { Spinner } from '../components/ui/Spinner'
import { useAuth } from '../hooks/useAuth'
import { ETIQUETA_ROL } from '../lib/roles'
import type { Rol } from '../types/usuario'
import { menuDe } from './navegacion'

const ID_MENU_MOVIL = 'menu-movil'

function claseItem({ isActive }: { isActive: boolean }) {
  return [
    'block rounded-md px-3 py-2 text-sm font-medium',
    focoMarino,
    isActive ? estiloSeleccionado : 'text-slate-700 hover:bg-slate-100',
  ].join(' ')
}

/** Lista de items del menú del rol. El item activo lleva aria-current="page" (NavLink). */
function Menu({ rol, onNavegar }: { rol: Rol; onNavegar?: () => void }) {
  return (
    <ul className="space-y-1">
      {menuDe(rol).map((seccion) => (
        <li key={seccion.ruta}>
          <NavLink to={seccion.ruta} className={claseItem} onClick={onNavegar}>
            {seccion.etiqueta}
          </NavLink>
        </li>
      ))}
    </ul>
  )
}

function IconoMenu({ abierto }: { abierto: boolean }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className="size-6"
      fill="none"
      stroke="currentColor"
    >
      {abierto ? (
        <path strokeLinecap="round" strokeWidth={2} d="M6 6l12 12M18 6L6 18" />
      ) : (
        <path strokeLinecap="round" strokeWidth={2} d="M4 7h16M4 12h16M4 17h16" />
      )}
    </svg>
  )
}

/**
 * Layout de las pantallas con sesión: encabezado con el usuario, su rol y el botón
 * de cerrar sesión, y el menú de su rol (barra lateral en escritorio, desplegable
 * con botón en celular).
 */
export function LayoutPrivado() {
  const { usuario } = useAuth()
  const [menuAbierto, setMenuAbierto] = useState(false)
  const botonMenuRef = useRef<HTMLButtonElement>(null)
  const { pathname } = useLocation()

  // Al cambiar de ruta (incluso con atrás/adelante del navegador) se cierra el menú.
  const [rutaAnterior, setRutaAnterior] = useState(pathname)
  if (rutaAnterior !== pathname) {
    setRutaAnterior(pathname)
    setMenuAbierto(false)
  }

  useEffect(() => {
    if (!menuAbierto) return
    function alPresionarTecla(evento: KeyboardEvent) {
      if (evento.key === 'Escape') {
        setMenuAbierto(false)
        botonMenuRef.current?.focus()
      }
    }
    document.addEventListener('keydown', alPresionarTecla)
    return () => document.removeEventListener('keydown', alPresionarTecla)
  }, [menuAbierto])

  // Sin sesión no hay menú: ProtectedRoute redirige al login.
  if (!usuario) return <Outlet />

  // Un Cliente ve también el nombre de su comercio, por ejemplo "Cliente · Almacén Prueba".
  const quien = usuario.comercio
    ? `${ETIQUETA_ROL[usuario.rol]} · ${usuario.comercio.nombre_fantasia}`
    : ETIQUETA_ROL[usuario.rol]

  return (
    <div className="min-h-dvh bg-slate-50 print:min-h-0 print:bg-white">
      {/* En escritorio, alto fijo: el menú lateral se ubica justo debajo (ver más abajo). */}
      <header className="md:h-encabezado sticky top-0 z-10 border-b border-slate-200 bg-white print:hidden">
        <div className="relative flex items-center gap-3 px-4 py-3 sm:px-6 md:h-full md:py-0">
          <button
            ref={botonMenuRef}
            type="button"
            className="-ml-1 inline-flex size-11 items-center justify-center rounded-md text-slate-700 hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none md:hidden"
            aria-expanded={menuAbierto}
            aria-controls={ID_MENU_MOVIL}
            aria-label={menuAbierto ? 'Cerrar menú' : 'Abrir menú'}
            onClick={() => setMenuAbierto((abierto) => !abierto)}
          >
            <IconoMenu abierto={menuAbierto} />
          </button>
          {/* Justo después del botón, para que el siguiente Tab entre al menú. */}
          {menuAbierto && (
            <nav
              id={ID_MENU_MOVIL}
              aria-label="Menú principal"
              className="absolute inset-x-0 top-full border-b border-slate-200 bg-white px-4 py-3 shadow-md md:hidden"
            >
              <p className="mb-2 text-sm text-slate-600 sm:hidden">
                <span className="font-medium text-slate-900">{usuario.nombre}</span> · {quien}
              </p>
              <Menu rol={usuario.rol} onNavegar={() => setMenuAbierto(false)} />
            </nav>
          )}

          {/* En celular solo el ícono, para dejar lugar al carrito y al botón de salir. */}
          <img src={iconoPreventa} alt="Preventa" className="size-9 sm:hidden" />
          <img src={logoHorizontal} alt="Preventa" className="hidden h-8 w-auto sm:block" />

          <div className="ml-auto flex items-center gap-3">
            <p className="hidden max-w-xs text-right text-sm leading-tight sm:block">
              <span className="block truncate font-medium text-slate-900">{usuario.nombre}</span>
              <span className="block truncate text-slate-500">{quien}</span>
            </p>
            {usuario.rol === 'CLIENTE' && <IndicadorCarrito />}
            <BotonCerrarSesion />
          </div>
        </div>
      </header>

      <div className="md:flex">
        {/*
          En escritorio el menú queda fijo al scrollear: sticky justo debajo del encabezado
          (también sticky, con el alto --spacing-encabezado) y con el alto de pantalla que
          queda libre. Scrollea la página, con la barra del navegador, y no el menú; si el
          menú es más alto que la pantalla, tiene su propia barra. En celular no se muestra.
        */}
        <nav
          aria-label="Menú principal"
          className="md:top-encabezado hidden w-56 shrink-0 border-r border-slate-200 bg-white p-3 md:sticky md:block md:h-[calc(100dvh-var(--spacing-encabezado))] md:self-start md:overflow-y-auto print:hidden"
        >
          <Menu rol={usuario.rol} />
        </nav>
        <main className="min-w-0 flex-1">
          {/* Mientras se descarga la pantalla (carga diferida), el menú queda visible. */}
          <Suspense
            fallback={
              <p role="status" className="flex items-center gap-2 p-4 text-slate-600 sm:p-6">
                <Spinner /> Cargando…
              </p>
            }
          >
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  )
}
