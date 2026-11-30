import { useState } from 'react'

import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { traducirError } from '../../lib/errores'
import type { Zona } from '../../types/zona'
import { mensajeParaZona } from './mensajes'
import { useCambiarEstadoZona } from './queries'

/** Confirmación para activar o desactivar una zona (baja lógica, RN-09). */
export function ConfirmarEstadoZona({ zona, onCerrar }: { zona: Zona; onCerrar: () => void }) {
  const cambiar = useCambiarEstadoZona()
  const [error, setError] = useState<string | null>(null)
  const desactivar = zona.activo

  function confirmar() {
    setError(null)
    cambiar.mutate(
      { id: zona.id, activar: !desactivar },
      { onSuccess: onCerrar, onError: (e) => setError(mensajeParaZona(traducirError(e))) },
    )
  }

  const nombre = <strong className="font-medium text-slate-900">{zona.nombre}</strong>

  return (
    <DialogoConfirmacion
      titulo={desactivar ? 'Desactivar zona' : 'Activar zona'}
      textoConfirmar={desactivar ? 'Desactivar' : 'Activar'}
      variante={desactivar ? 'peligro' : 'primario'}
      pendiente={cambiar.isPending}
      error={error}
      onConfirmar={confirmar}
      onCerrar={onCerrar}
    >
      {desactivar ? (
        <p>
          {nombre} no se va a poder asignar a clientes nuevos. Solo se puede desactivar si no tiene
          clientes activos. La zona no se borra y la podés volver a activar.
        </p>
      ) : (
        <p>{nombre} se va a poder asignar a clientes de nuevo.</p>
      )}
    </DialogoConfirmacion>
  )
}
