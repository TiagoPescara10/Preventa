import { type ReactNode, useEffect, useId, useRef } from 'react'

const ENFOCABLES =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'

interface Props {
  titulo: string
  /** Se llama con Escape o con el botón de cerrar. */
  onCerrar: () => void
  /** Mientras es true, Escape no cierra (por ejemplo, mientras se guarda). */
  bloqueado?: boolean
  children: ReactNode
}

/**
 * Diálogo modal accesible: role="dialog", aria-modal, título asociado, foco inicial
 * en el primer control, Tab encerrado dentro del diálogo, Escape para cerrar y el
 * foco vuelve al elemento que lo abrió.
 */
export function Modal({ titulo, onCerrar, bloqueado = false, children }: Props) {
  const idTitulo = useId()
  const dialogoRef = useRef<HTMLDivElement>(null)

  // Valores actuales para el listener de teclado, sin re-suscribirlo en cada render.
  const onCerrarRef = useRef(onCerrar)
  const bloqueadoRef = useRef(bloqueado)
  useEffect(() => {
    onCerrarRef.current = onCerrar
    bloqueadoRef.current = bloqueado
  })

  useEffect(() => {
    const anterior = document.activeElement as HTMLElement | null
    const dialogo = dialogoRef.current!
    const primero = dialogo.querySelector<HTMLElement>(
      'input:not([disabled]), select:not([disabled]), textarea:not([disabled])',
    )
    ;(primero ?? dialogo.querySelector<HTMLElement>(ENFOCABLES) ?? dialogo).focus()

    function alPresionarTecla(evento: KeyboardEvent) {
      if (evento.key === 'Escape' && !bloqueadoRef.current) {
        evento.stopPropagation()
        onCerrarRef.current()
        return
      }
      if (evento.key !== 'Tab') return
      const enfocables = [...dialogo.querySelectorAll<HTMLElement>(ENFOCABLES)]
      if (enfocables.length === 0) return
      const inicio = enfocables[0]
      const fin = enfocables[enfocables.length - 1]
      if (evento.shiftKey && document.activeElement === inicio) {
        evento.preventDefault()
        fin.focus()
      } else if (!evento.shiftKey && document.activeElement === fin) {
        evento.preventDefault()
        inicio.focus()
      }
    }

    document.addEventListener('keydown', alPresionarTecla)
    return () => {
      document.removeEventListener('keydown', alPresionarTecla)
      anterior?.focus()
    }
  }, [])

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/50 p-0 sm:items-center sm:p-4">
      <div
        ref={dialogoRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={idTitulo}
        tabIndex={-1}
        className="max-h-[90dvh] w-full overflow-y-auto rounded-t-lg bg-white p-5 shadow-xl focus:outline-none sm:max-w-md sm:rounded-lg sm:p-6"
      >
        <h2 id={idTitulo} className="text-lg font-semibold text-slate-900">
          {titulo}
        </h2>
        <div className="mt-4">{children}</div>
      </div>
    </div>
  )
}
