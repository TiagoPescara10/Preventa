import type { ReactNode } from 'react'

import { formatearFecha, formatearFechaHora, formatearMoneda } from '../../lib/format'
import type { CambioDeEstado, Pedido, Perspectiva } from '../../types/pedido'
import { COLOR_ESTADO, NOMBRE_ESTADO } from './estados'
import { EtiquetaEstadoPedido } from './EtiquetaEstadoPedido'

interface Props {
  pedido: Pedido
  /**
   * Botones de acción debajo del aviso de corte (modificar y cancelar llegan en HU-12;
   * el operador sumará los de avanzar estado). Sin acciones no ocupa lugar.
   */
  acciones?: ReactNode
  /** Muestra el comercio en el encabezado (para el panel del operador). */
  mostrarComercio?: boolean
  /** Nivel del título: h1 en una pantalla propia, h2 dentro de otra (por ejemplo un panel). */
  nivelTitulo?: 'h1' | 'h2'
  /** Para los textos: "Podés modificarlo" (cliente) o "Se puede modificar" (distribuidora). */
  perspectiva?: Perspectiva
}

const AVISO_CORTE: Record<Perspectiva, string> = {
  cliente: 'Podés modificarlo o cancelarlo hasta el',
  distribuidora: 'Se puede modificar o cancelar hasta el',
}

function Seccion({ titulo, children }: { titulo: string; children: ReactNode }) {
  const id = `detalle-${titulo.toLowerCase().replace(/\s+/g, '-')}`
  return (
    <section aria-labelledby={id} className="space-y-3">
      <h2 id={id} className="text-lg font-semibold text-slate-900">
        {titulo}
      </h2>
      {children}
    </section>
  )
}

function Items({ pedido }: { pedido: Pedido }) {
  return (
    <ul
      aria-label="Productos del pedido"
      className="divide-y divide-slate-100 rounded-lg bg-white ring-1 ring-slate-200"
    >
      {pedido.items.map((item) => (
        <li
          key={item.producto}
          aria-label={item.nombre}
          className="flex items-start justify-between gap-3 p-4"
        >
          <div className="min-w-0">
            <p className="font-medium text-slate-900">{item.nombre}</p>
            <p className="text-sm text-slate-600">
              {item.presentacion} · <span className="text-slate-500">{item.codigo}</span>
            </p>
            <p className="mt-1 text-sm text-slate-700 tabular-nums">
              {item.cantidad} {item.cantidad === 1 ? 'bulto' : 'bultos'} ×{' '}
              {formatearMoneda(item.precio_unitario)}
            </p>
          </div>
          <p className="shrink-0 text-right">
            <span className="sr-only">Subtotal: </span>
            <span className="font-semibold text-slate-900 tabular-nums">
              {formatearMoneda(item.subtotal)}
            </span>
          </p>
        </li>
      ))}
      <li className="flex items-center justify-between gap-3 bg-slate-50 p-4">
        <span className="font-medium text-slate-700">Total</span>
        <span className="text-lg font-semibold text-slate-900 tabular-nums">
          {formatearMoneda(pedido.total)}
        </span>
      </li>
    </ul>
  )
}

function textoDelCambio(cambio: CambioDeEstado): string {
  if (cambio.estado_anterior === null) return 'Pedido confirmado'
  return NOMBRE_ESTADO[cambio.estado_nuevo]
}

/** Historial de estados como línea de tiempo, del primero al último. */
function LineaDeTiempo({ historial }: { historial: CambioDeEstado[] }) {
  return (
    <ol aria-label="Historial de estados" className="space-y-0">
      {historial.map((cambio, i) => {
        const ultimo = i === historial.length - 1
        return (
          <li key={`${cambio.fecha}-${i}`} className="relative flex gap-3 pb-5 last:pb-0">
            {!ultimo && (
              <span
                aria-hidden="true"
                className="absolute top-4 left-[7px] h-full w-0.5 bg-slate-200"
              />
            )}
            <span
              aria-hidden="true"
              className={`relative mt-1 size-4 shrink-0 rounded-full ring-4 ring-white ${COLOR_ESTADO[cambio.estado_nuevo].punto}`}
            />
            <div className="min-w-0">
              <p className={`font-medium ${ultimo ? 'text-slate-900' : 'text-slate-700'}`}>
                {textoDelCambio(cambio)}
              </p>
              <p className="text-sm text-slate-600">
                <time dateTime={cambio.fecha}>{formatearFechaHora(cambio.fecha)}</time>
              </p>
              {cambio.motivo && (
                <p className="mt-1 rounded-md bg-slate-50 px-3 py-2 text-sm text-slate-700 ring-1 ring-slate-200">
                  Motivo: {cambio.motivo}
                </p>
              )}
            </div>
          </li>
        )
      })}
    </ol>
  )
}

/**
 * Detalle de un pedido: encabezado (número, estado, entrega y total), ítems, aviso de
 * hasta cuándo se puede modificar e historial de estados. No pide datos: recibe el
 * pedido, así lo usan la pantalla del CLIENTE y el panel del operador.
 */
export function DetallePedido({
  pedido,
  acciones,
  mostrarComercio = false,
  nivelTitulo: Titulo = 'h1',
  perspectiva = 'cliente',
}: Props) {
  const bultos = pedido.items.reduce((suma, i) => suma + i.cantidad, 0)

  return (
    <article aria-labelledby="detalle-pedido-titulo" className="space-y-6">
      <header className="space-y-3 rounded-lg bg-white p-4 ring-1 ring-slate-200 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Titulo id="detalle-pedido-titulo" className="text-2xl font-semibold text-slate-900">
            Pedido {pedido.numero}
          </Titulo>
          <EtiquetaEstadoPedido estado={pedido.estado} />
        </div>
        {mostrarComercio && <p className="text-slate-700">{pedido.comercio}</p>}
        <dl className="grid grid-cols-2 gap-3 text-sm">
          <div>
            <dt className="text-slate-500">Entrega</dt>
            <dd className="font-medium text-slate-900">{formatearFecha(pedido.fecha_entrega)}</dd>
          </div>
          <div className="text-right">
            <dt className="text-slate-500">Total</dt>
            <dd className="text-lg font-semibold text-slate-900 tabular-nums">
              {formatearMoneda(pedido.total)}
            </dd>
          </div>
          <div className="col-span-2 text-slate-600">
            <dt className="sr-only">Contenido</dt>
            <dd>
              {pedido.items.length} {pedido.items.length === 1 ? 'producto' : 'productos'} ·{' '}
              {bultos} {bultos === 1 ? 'bulto' : 'bultos'}
            </dd>
          </div>
        </dl>
      </header>

      {(pedido.puede_modificar || acciones) && (
        <div className="space-y-3">
          {pedido.puede_modificar && (
            <p className="rounded-lg bg-sky-50 p-4 text-sm text-sky-900 ring-1 ring-sky-200">
              {AVISO_CORTE[perspectiva]} {formatearFechaHora(pedido.corte)}.
            </p>
          )}
          {acciones && <div className="flex flex-col gap-3 sm:flex-row">{acciones}</div>}
        </div>
      )}

      <Seccion titulo="Productos">
        <Items pedido={pedido} />
      </Seccion>

      {pedido.observaciones && (
        <Seccion titulo="Observaciones">
          <p className="rounded-lg bg-white p-4 whitespace-pre-line text-slate-700 ring-1 ring-slate-200">
            {pedido.observaciones}
          </p>
        </Seccion>
      )}

      <Seccion titulo="Historial">
        <div className="rounded-lg bg-white p-4 ring-1 ring-slate-200 sm:p-6">
          <LineaDeTiempo historial={pedido.historial} />
        </div>
      </Seccion>
    </article>
  )
}
