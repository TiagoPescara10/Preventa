import type { ButtonHTMLAttributes } from 'react'

type Variante = 'primario' | 'secundario' | 'peligro'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante }

/** 44 px de alto en el celular (área táctil); desde sm, la altura natural de siempre. */
export const ALTO_TACTIL = 'min-h-11 sm:min-h-0'

const ESTILOS: Record<Variante, string> = {
  primario: 'bg-slate-900 text-white hover:bg-slate-700',
  secundario: 'bg-white text-slate-900 ring-1 ring-slate-300 hover:bg-slate-50',
  peligro: 'bg-red-700 text-white hover:bg-red-600',
}

export function Button({
  className = '',
  type = 'button',
  variante = 'primario',
  ...props
}: Props) {
  return (
    <button
      type={type}
      className={`${ALTO_TACTIL} rounded-md px-4 py-2 text-sm font-medium focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:ring-offset-2 focus-visible:outline-none disabled:opacity-50 ${ESTILOS[variante]} ${className}`}
      {...props}
    />
  )
}
