import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'

import { AlertaError } from '../../components/ui/AlertaError'
import { Button } from '../../components/ui/Button'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { formatearFecha } from '../../lib/format'
import type { Pedido, Perspectiva } from '../../types/pedido'
import {
  type CancelacionForm,
  esquemaCancelacion,
  MAXIMO_MOTIVO,
  motivoObligatorio,
} from './modificacion'
import { useCancelarPedido } from './queries'

interface Props {
  pedido: Pedido
  perspectiva: Perspectiva
  onCerrar: () => void
}

/**
 * Confirmación de la cancelación de un pedido (HU-12 y HU-14). Antes del corte el motivo
 * es opcional; pasado el corte o con el pedido en preparación (solo ADMIN, RN-11) es
 * obligatorio: se valida acá y el backend lo vuelve a validar (su 400 queda debajo del
 * campo). Cualquier otro error (por ejemplo, el 409 si el corte pasó con el diálogo
 * abierto) se muestra dentro del diálogo.
 */
export function DialogoCancelarPedido({ pedido, perspectiva, onCerrar }: Props) {
  const cancelar = useCancelarPedido()
  // Se decide al abrir: si el corte pasa con el diálogo abierto, responde el backend.
  const [obligatorio] = useState(() => motivoObligatorio(pedido))
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<CancelacionForm>({
    resolver: zodResolver(esquemaCancelacion(obligatorio)),
    defaultValues: { motivo: '' },
  })

  const onSubmit = handleSubmit(({ motivo }) => {
    setErrorGeneral(null)
    cancelar.mutate(
      { id: pedido.id, motivo: motivo.trim() },
      {
        onSuccess: onCerrar,
        onError: (error) => {
          const t = traducirError(error)
          if (t.codigo === 'RN-11' && t.status === 400) {
            setError('motivo', { message: t.mensaje })
          } else {
            setErrorGeneral(aplicarErrorDelBackend(error, ['motivo'], setError))
          }
        },
      },
    )
  })

  const enviando = cancelar.isPending
  const delComercio = perspectiva === 'distribuidora' ? ` de ${pedido.comercio}` : ''

  return (
    <Modal
      titulo={`¿Cancelar el pedido ${pedido.numero}?`}
      onCerrar={onCerrar}
      bloqueado={enviando}
    >
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={enviando}>
        <div className="space-y-2 text-sm text-slate-700">
          <p>
            Se cancela el pedido {pedido.numero}
            {delComercio} para el {formatearFecha(pedido.fecha_entrega)}. Los productos vuelven al
            stock y no se puede deshacer.
          </p>
          {obligatorio && (
            <p className="rounded-md bg-amber-50 p-3 text-amber-900 ring-1 ring-amber-200">
              {pedido.estado === 'EN_PREPARACION'
                ? 'El pedido ya está en preparación'
                : 'Ya pasó el corte'}
              : el motivo es obligatorio y queda en el historial.
            </p>
          )}
        </div>
        <Campo
          id="cancelar-motivo"
          label={obligatorio ? 'Motivo' : 'Motivo (opcional)'}
          error={errors.motivo?.message}
          ayuda={obligatorio ? undefined : 'Queda en el historial del pedido.'}
        >
          {(props) => (
            <textarea
              rows={3}
              maxLength={MAXIMO_MOTIVO}
              placeholder={
                perspectiva === 'cliente'
                  ? 'Por ejemplo: me equivoqué de productos'
                  : 'Por ejemplo: el comercio pidió cancelarlo por teléfono'
              }
              className={estiloControl}
              aria-required={obligatorio || undefined}
              {...props}
              {...register('motivo')}
            />
          )}
        </Campo>
        <AlertaError mensaje={errorGeneral} />
        <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
          <Button variante="secundario" onClick={onCerrar} disabled={enviando}>
            Volver
          </Button>
          <Button
            type="submit"
            variante="peligro"
            disabled={enviando}
            className="flex items-center justify-center gap-2"
          >
            {enviando && <Spinner />}
            {enviando ? 'Cancelando…' : 'Cancelar pedido'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
