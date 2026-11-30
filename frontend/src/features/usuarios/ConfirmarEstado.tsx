import { useState } from 'react'

import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { traducirError } from '../../lib/errores'
import type { UsuarioAdmin } from '../../types/usuario'
import { mensajeParaUsuario } from './mensajes'
import { useCambiarEstadoUsuario } from './queries'

/** Confirmación para activar o desactivar un usuario (baja lógica, RN-09). */
export function ConfirmarEstado({
  usuario,
  onCerrar,
}: {
  usuario: UsuarioAdmin
  onCerrar: () => void
}) {
  const cambiar = useCambiarEstadoUsuario()
  const [error, setError] = useState<string | null>(null)
  const desactivar = usuario.activo

  function confirmar() {
    setError(null)
    cambiar.mutate(
      { id: usuario.id, activar: !desactivar },
      { onSuccess: onCerrar, onError: (e) => setError(mensajeParaUsuario(traducirError(e))) },
    )
  }

  const quien = (
    <>
      <strong className="font-medium text-slate-900">{usuario.nombre}</strong> ({usuario.email})
    </>
  )

  return (
    <DialogoConfirmacion
      titulo={desactivar ? 'Desactivar usuario' : 'Activar usuario'}
      textoConfirmar={desactivar ? 'Desactivar' : 'Activar'}
      variante={desactivar ? 'peligro' : 'primario'}
      pendiente={cambiar.isPending}
      error={error}
      onConfirmar={confirmar}
      onCerrar={onCerrar}
    >
      {desactivar ? (
        <p>
          {quien} no va a poder iniciar sesión. El usuario no se borra y lo podés volver a activar.
        </p>
      ) : (
        <p>{quien} va a poder iniciar sesión de nuevo.</p>
      )}
    </DialogoConfirmacion>
  )
}
