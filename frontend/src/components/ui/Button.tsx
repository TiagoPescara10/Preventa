import type { ButtonHTMLAttributes } from 'react'

import { colorPrimario, focoMarino, focoSobreMarino } from './estilos'

type Variante = 'primario' | 'secundario' | 'peligro'

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variante?: Variante
  /** Va sobre una superficie marina: el anillo de foco pasa a blanco para que se vea. */
  sobreFondoOscuro?: boolean
}

/** 44 px de alto en el celular (área táctil); desde sm, la altura natural de siempre. */
export const ALTO_TACTIL = 'min-h-11 sm:min-h-0'

const COLORES: Record<Variante, string> = {
  primario: colorPrimario,
  secundario: 'bg-white text-slate-900 ring-1 ring-slate-300 hover:bg-slate-50',
  peligro: 'bg-red-700 text-white hover:bg-red-600',
}

export function Button({
  className = '',
  type = 'button',
  variante = 'primario',
  sobreFondoOscuro = false,
  ...props
}: Props) {
  // Un solo juego de clases de foco por botón: en Tailwind no gana la última clase escrita
  // sino el orden de la hoja de estilos, así que no se pisan desde className.
  const foco = sobreFondoOscuro ? focoSobreMarino : focoMarino
  return (
    <button
      type={type}
      className={`${ALTO_TACTIL} rounded-md px-4 py-2 text-sm font-medium disabled:opacity-50 ${COLORES[variante]} ${foco} ${className}`}
      {...props}
    />
  )
}
