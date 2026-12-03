import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { estiloControl } from '../../components/ui/estilos'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import { notificar } from '../../lib/notificaciones'
import type { EstadoPedido } from '../../types/pedido'
import { type Paso, SIGUIENTES_PASOS } from './estados'
import { useCambiarEstado } from './queries'

interface Props {
  pedido: { id: number; numero: string; estado: EstadoPedido }
  /** Botones chicos, para una fila de tabla. */
  compacto?: boolean
}

const MAXIMO_MOTIVO = 500

/**
 * Botones con el siguiente paso del pedido (RN-10): «Pasar a preparación», «Despachar»,
 * «Marcar entregado» y «No entregado». Los pasos hacia adelante se aplican al tocarlos;
 * «No entregado» pide confirmación (devuelve el stock y es final) y un motivo opcional.
 * Al terminar se refrescan el panel, las tablas y el detalle.
 */
export function AccionesEstado({ pedido, compacto = false }: Props) {
  const cambiar = useCambiarEstado()
  const [confirmando, setConfirmando] = useState<Paso | null>(null)
  const [motivo, setMotivo] = useState('')
  const pasos = SIGUIENTES_PASOS[pedido.estado]
  if (pasos.length === 0) return null

  function aplicar(paso: Paso, motivoDelCambio = '') {
    cambiar.mutate(
      { id: pedido.id, estado: paso.estado, motivo: motivoDelCambio.trim() },
      {
        // El aviso de éxito lo da useCambiarEstado.
        onSuccess: cerrar,
        // En el diálogo el error se muestra adentro; si no, como aviso.
        onError: (error) => {
          if (!paso.confirmar) notificar.error(error)
        },
      },
    )
  }

  function cerrar() {
    setConfirmando(null)
    setMotivo('')
    cambiar.reset()
  }

  const clase = compacto ? 'px-3 py-1.5 whitespace-nowrap' : 'w-full sm:w-auto'

  return (
    <div className="flex flex-wrap gap-2">
      {pasos.map((paso) => (
        <Button
          key={paso.estado}
          variante={paso.confirmar ? 'secundario' : 'primario'}
          className={`flex items-center justify-center gap-2 ${clase}`}
          aria-label={`${paso.texto}: ${pedido.numero}`}
          disabled={cambiar.isPending}
          onClick={() => (paso.confirmar ? setConfirmando(paso) : aplicar(paso))}
        >
          {cambiar.isPending && cambiar.variables?.estado === paso.estado && !paso.confirmar && (
            <Spinner />
          )}
          {paso.texto}
        </Button>
      ))}

      {confirmando && (
        <DialogoConfirmacion
          titulo={`¿Marcar ${pedido.numero} como no entregado?`}
          textoConfirmar="Marcar no entregado"
          variante="peligro"
          pendiente={cambiar.isPending}
          error={cambiar.isError ? traducirError(cambiar.error).mensaje : null}
          onConfirmar={() => aplicar(confirmando, motivo)}
          onCerrar={cerrar}
        >
          <p>
            El stock de sus productos vuelve al depósito y el pedido queda cerrado: no se puede
            volver a despachar.
          </p>
          <label htmlFor={`motivo-${pedido.id}`} className="mt-4 mb-1 block font-medium">
            Motivo (opcional)
          </label>
          <textarea
            id={`motivo-${pedido.id}`}
            className={estiloControl}
            rows={2}
            maxLength={MAXIMO_MOTIVO}
            placeholder="Por ejemplo: el local estaba cerrado"
            value={motivo}
            onChange={(e) => setMotivo(e.target.value)}
          />
        </DialogoConfirmacion>
      )}
    </div>
  )
}
