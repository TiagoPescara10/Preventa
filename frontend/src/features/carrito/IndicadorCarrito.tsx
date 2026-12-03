import { Link } from 'react-router'

import { useCarrito } from './useCarrito'

/** Acceso al carrito en el encabezado, con la cantidad de productos (solo CLIENTE). */
export function IndicadorCarrito() {
  const { cantidadProductos } = useCarrito()
  const texto =
    cantidadProductos === 0
      ? 'Carrito vacío'
      : `Carrito: ${cantidadProductos} ${cantidadProductos === 1 ? 'producto' : 'productos'}`

  return (
    <Link
      to="/carrito"
      aria-label={texto}
      className="relative inline-flex min-h-11 min-w-11 items-center justify-center rounded-md text-slate-700 hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none"
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="size-6"
        fill="none"
        stroke="currentColor"
      >
        <path
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth={2}
          d="M3 4h2l2.4 10.2a1.5 1.5 0 0 0 1.5 1.1h8.6a1.5 1.5 0 0 0 1.4-1l2-6.3H6.2M10 20h.01M17 20h.01"
        />
      </svg>
      {cantidadProductos > 0 && (
        <span
          aria-hidden="true"
          className="absolute -top-0.5 -right-0.5 flex min-w-5 items-center justify-center rounded-full bg-emerald-600 px-1 text-xs font-semibold text-white"
        >
          {cantidadProductos > 99 ? '99+' : cantidadProductos}
        </span>
      )}
    </Link>
  )
}
