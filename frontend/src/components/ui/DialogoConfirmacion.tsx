import type { ReactNode } from 'react'

import { AlertaError } from './AlertaError'
import { Button } from './Button'
import { Modal } from './Modal'
import { Spinner } from './Spinner'

interface Props {
  titulo: string
  /** Qué va a pasar si se confirma. */
  children: ReactNode
  textoConfirmar: string
  variante?: 'primario' | 'peligro'
  /** true mientras se ejecuta la acción: deshabilita los botones y Escape. */
  pendiente: boolean
  /** Error de la acción. Se muestra dentro del diálogo, que queda abierto. */
  error: string | null
  onConfirmar: () => void
  onCerrar: () => void
}

/** Diálogo para confirmar una acción (por ejemplo, activar o desactivar). */
export function DialogoConfirmacion({
  titulo,
  children,
  textoConfirmar,
  variante = 'primario',
  pendiente,
  error,
  onConfirmar,
  onCerrar,
}: Props) {
  return (
    <Modal titulo={titulo} onCerrar={onCerrar} bloqueado={pendiente}>
      <div className="text-sm text-slate-700">{children}</div>

      <AlertaError mensaje={error} className="mt-4" />

      <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button variante="secundario" onClick={onCerrar} disabled={pendiente}>
          {error ? 'Cerrar' : 'Cancelar'}
        </Button>
        <Button
          variante={variante}
          onClick={onConfirmar}
          disabled={pendiente}
          className="flex items-center justify-center gap-2"
        >
          {pendiente && <Spinner />}
          {textoConfirmar}
        </Button>
      </div>
    </Modal>
  )
}
