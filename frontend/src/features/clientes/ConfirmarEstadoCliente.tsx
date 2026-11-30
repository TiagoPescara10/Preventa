import { useState } from 'react'

import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { traducirError } from '../../lib/errores'
import type { Cliente } from '../../types/cliente'
import { useCambiarEstadoCliente } from './queries'

/**
 * Confirmación para activar o desactivar un comercio (baja lógica, RN-09). Si su zona
 * está inactiva, el backend no lo activa (409) y el diálogo muestra por qué.
 */
export function ConfirmarEstadoCliente({
  cliente,
  onCerrar,
}: {
  cliente: Cliente
  onCerrar: () => void
}) {
  const cambiar = useCambiarEstadoCliente()
  const [error, setError] = useState<string | null>(null)
  const desactivar = cliente.activo

  function confirmar() {
    setError(null)
    cambiar.mutate(
      { id: cliente.id, activar: !desactivar },
      { onSuccess: onCerrar, onError: (e) => setError(traducirError(e).mensaje) },
    )
  }

  const nombre = <strong className="font-medium text-slate-900">{cliente.nombre_fantasia}</strong>

  return (
    <DialogoConfirmacion
      titulo={desactivar ? 'Desactivar cliente' : 'Activar cliente'}
      textoConfirmar={desactivar ? 'Desactivar' : 'Activar'}
      variante={desactivar ? 'peligro' : 'primario'}
      pendiente={cambiar.isPending}
      error={error}
      onConfirmar={confirmar}
      onCerrar={onCerrar}
    >
      {desactivar ? (
        <p>
          {nombre} no va a poder hacer pedidos. El cliente no se borra y lo podés volver a activar.
        </p>
      ) : (
        <p>
          {nombre} va a poder hacer pedidos de nuevo. Su zona ({cliente.zona.nombre}) tiene que
          estar activa.
        </p>
      )}
    </DialogoConfirmacion>
  )
}
