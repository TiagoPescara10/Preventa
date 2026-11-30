import { useState } from 'react'

import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { traducirError } from '../../lib/errores'
import type { ListaPrecios } from '../../types/catalogo'
import { useCambiarEstadoLista } from './queries'

/**
 * Confirmación para activar o desactivar una lista (baja lógica, RN-09). Si está
 * asignada a clientes activos el backend responde 409 y el diálogo muestra su detalle
 * ("está asignada a N cliente(s) activo(s)...").
 */
export function ConfirmarEstadoLista({
  lista,
  onCerrar,
}: {
  lista: ListaPrecios
  onCerrar: () => void
}) {
  const cambiar = useCambiarEstadoLista()
  const [error, setError] = useState<string | null>(null)
  const desactivar = lista.activo

  function confirmar() {
    setError(null)
    cambiar.mutate(
      { id: lista.id, activar: !desactivar },
      { onSuccess: onCerrar, onError: (e) => setError(traducirError(e).mensaje) },
    )
  }

  const nombre = <strong className="font-medium text-slate-900">{lista.nombre}</strong>

  return (
    <DialogoConfirmacion
      titulo={desactivar ? 'Desactivar lista de precios' : 'Activar lista de precios'}
      textoConfirmar={desactivar ? 'Desactivar' : 'Activar'}
      variante={desactivar ? 'peligro' : 'primario'}
      pendiente={cambiar.isPending}
      error={error}
      onConfirmar={confirmar}
      onCerrar={onCerrar}
    >
      {desactivar ? (
        <p>
          {nombre} no se va a poder asignar a clientes. Solo se puede desactivar si ningún cliente
          activo la usa. La lista y sus precios no se borran.
        </p>
      ) : (
        <p>{nombre} se va a poder asignar a clientes de nuevo.</p>
      )}
    </DialogoConfirmacion>
  )
}
