import { type KeyboardEvent, type ReactNode, useId, useRef } from 'react'

export interface Pestana<Id extends string> {
  id: Id
  titulo: string
}

interface Props<Id extends string> {
  /** Nombre accesible del grupo de pestañas. */
  etiqueta: string
  pestanas: readonly Pestana<Id>[]
  activa: Id
  onCambiar: (id: Id) => void
  /** Contenido de la pestaña activa (las demás no se montan). */
  children: ReactNode
}

/**
 * Pestañas accesibles (patrón WAI-ARIA "tabs" con activación automática): role
 * tablist/tab/tabpanel, solo la pestaña activa entra en el orden de Tab y las flechas,
 * Inicio y Fin mueven entre pestañas.
 */
export function Pestanas<Id extends string>({
  etiqueta,
  pestanas,
  activa,
  onCambiar,
  children,
}: Props<Id>) {
  const base = useId()
  const botones = useRef(new Map<Id, HTMLButtonElement>())
  const idTab = (id: Id) => `${base}-tab-${id}`
  const idPanel = (id: Id) => `${base}-panel-${id}`

  function alPresionarTecla(evento: KeyboardEvent<HTMLDivElement>) {
    const indice = pestanas.findIndex((p) => p.id === activa)
    const destinos: Record<string, number> = {
      ArrowRight: (indice + 1) % pestanas.length,
      ArrowLeft: (indice - 1 + pestanas.length) % pestanas.length,
      Home: 0,
      End: pestanas.length - 1,
    }
    const destino = destinos[evento.key]
    if (destino === undefined) return
    evento.preventDefault()
    const id = pestanas[destino].id
    onCambiar(id)
    botones.current.get(id)?.focus()
  }

  return (
    <div>
      <div
        role="tablist"
        aria-label={etiqueta}
        className="flex gap-1 border-b border-slate-200"
        onKeyDown={alPresionarTecla}
      >
        {pestanas.map((p) => {
          const seleccionada = p.id === activa
          return (
            <button
              key={p.id}
              ref={(el) => {
                if (el) botones.current.set(p.id, el)
                else botones.current.delete(p.id)
              }}
              type="button"
              role="tab"
              id={idTab(p.id)}
              aria-selected={seleccionada}
              aria-controls={idPanel(p.id)}
              tabIndex={seleccionada ? 0 : -1}
              onClick={() => onCambiar(p.id)}
              className={`-mb-px min-h-11 rounded-t-md border-b-2 px-4 py-2 text-sm font-medium focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none sm:min-h-0 ${
                seleccionada
                  ? 'border-slate-900 text-slate-900'
                  : 'border-transparent text-slate-600 hover:text-slate-900'
              }`}
            >
              {p.titulo}
            </button>
          )
        })}
      </div>
      <div
        role="tabpanel"
        id={idPanel(activa)}
        aria-labelledby={idTab(activa)}
        tabIndex={0}
        className="pt-4 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none"
      >
        {children}
      </div>
    </div>
  )
}
