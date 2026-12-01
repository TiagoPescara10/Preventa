import type { EstadoPedido } from '../../types/pedido'
import { COLOR_ESTADO, NOMBRE_ESTADO } from './estados'

/** Etiqueta con el nombre y el color del estado del pedido. */
export function EtiquetaEstadoPedido({ estado }: { estado: EstadoPedido }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${COLOR_ESTADO[estado].fondo}`}
    >
      <span aria-hidden="true" className={`size-1.5 rounded-full ${COLOR_ESTADO[estado].punto}`} />
      {NOMBRE_ESTADO[estado]}
    </span>
  )
}
