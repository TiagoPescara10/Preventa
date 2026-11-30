import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { Modal } from '../../components/ui/Modal'
import { Spinner } from '../../components/ui/Spinner'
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

  return (
    <Modal
      titulo={desactivar ? 'Desactivar usuario' : 'Activar usuario'}
      onCerrar={onCerrar}
      bloqueado={cambiar.isPending}
    >
      <p className="text-sm text-slate-700">
        {desactivar ? (
          <>
            <strong className="font-medium text-slate-900">{usuario.nombre}</strong> (
            {usuario.email}) no va a poder iniciar sesión. El usuario no se borra y lo podés volver
            a activar.
          </>
        ) : (
          <>
            <strong className="font-medium text-slate-900">{usuario.nombre}</strong> (
            {usuario.email}) va a poder iniciar sesión de nuevo.
          </>
        )}
      </p>

      {error && (
        <p
          role="alert"
          className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800 ring-1 ring-red-200"
        >
          {error}
        </p>
      )}

      <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
        <Button variante="secundario" onClick={onCerrar} disabled={cambiar.isPending}>
          {error ? 'Cerrar' : 'Cancelar'}
        </Button>
        <Button
          variante={desactivar ? 'peligro' : 'primario'}
          onClick={confirmar}
          disabled={cambiar.isPending}
          className="flex items-center justify-center gap-2"
        >
          {cambiar.isPending && <Spinner />}
          {desactivar ? 'Desactivar' : 'Activar'}
        </Button>
      </div>
    </Modal>
  )
}
