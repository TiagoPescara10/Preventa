import { useEffect, useRef } from 'react'
import { Link, useLocation, useParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { estiloPrimario } from '../../components/ui/estilos'
import { traducirError } from '../../lib/errores'
import { formatearFecha, formatearFechaHora, formatearMoneda } from '../../lib/format'
import type { Pedido, Perspectiva } from '../../types/pedido'
import type { EstadoConfirmacion } from '../carrito/ArmadoPedido'
import { usePedido } from './queries'

const enlacePrimario =
  'inline-flex w-full items-center justify-center rounded-md px-4 py-3 ' +
  `text-sm font-medium sm:w-auto ${estiloPrimario}`
const enlaceSecundario =
  'inline-flex w-full items-center justify-center rounded-md bg-white px-4 py-3 text-sm ' +
  'font-medium text-slate-900 ring-1 ring-slate-300 hover:bg-slate-50 sm:w-auto'

interface Props {
  perspectiva?: Perspectiva
}

/** Lo que cambia entre el CLIENTE (HU-09) y la distribuidora (HU-11). */
const SEGUN_PERSPECTIVA = {
  cliente: {
    detalle: (id: number) => `/mis-pedidos/${id}`,
    modificable: 'Podés modificarlo o cancelarlo hasta el',
    otro: { ruta: '/catalogo', texto: 'Volver al catálogo' },
    mientras: 'mientras armabas el pedido',
  },
  distribuidora: {
    detalle: (id: number) => `/pedidos/${id}`,
    modificable: 'Se puede modificar o cancelar hasta el',
    otro: { ruta: '/pedidos/nuevo', texto: 'Cargar otro pedido' },
    mientras: 'mientras se armaba el pedido',
  },
} satisfies Record<Perspectiva, unknown>

function Resumen({
  pedido,
  fechaEsperada,
  perspectiva,
}: {
  pedido: Pedido
  fechaEsperada?: string
  perspectiva: Perspectiva
}) {
  const textos = SEGUN_PERSPECTIVA[perspectiva]
  const titulo = useRef<HTMLHeadingElement>(null)
  // Al llegar a la pantalla, el foco va al título para que se anuncie la confirmación.
  useEffect(() => titulo.current?.focus(), [])
  const cambioLaFecha = fechaEsperada !== undefined && fechaEsperada !== pedido.fecha_entrega
  const bultos = pedido.items.reduce((suma, i) => suma + i.cantidad, 0)

  return (
    <div className="space-y-4">
      <div className="rounded-lg bg-white p-6 text-center ring-1 ring-emerald-200">
        <p aria-hidden="true" className="text-4xl">
          ✓
        </p>
        <h1
          ref={titulo}
          tabIndex={-1}
          className="mt-2 text-2xl font-semibold text-slate-900 focus:outline-none"
        >
          ¡Pedido confirmado!
        </h1>
        <p className="mt-1 text-slate-600">
          Número de pedido{' '}
          <strong className="text-lg font-semibold text-slate-900">{pedido.numero}</strong>
        </p>
        {perspectiva === 'distribuidora' && (
          <p className="mt-1 text-slate-700">Para {pedido.comercio}</p>
        )}
      </div>

      {cambioLaFecha && (
        <div
          role="alert"
          className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200"
        >
          Pasó el horario de corte {textos.mientras}, así que va en el reparto siguiente: el{' '}
          {formatearFecha(pedido.fecha_entrega)}.
        </div>
      )}

      <dl className="divide-y divide-slate-100 rounded-lg bg-white ring-1 ring-slate-200">
        <div className="flex justify-between gap-4 p-4">
          <dt className="text-slate-600">Entrega</dt>
          <dd className="text-right font-medium text-slate-900">
            {formatearFecha(pedido.fecha_entrega)}
          </dd>
        </div>
        <div className="flex justify-between gap-4 p-4">
          <dt className="text-slate-600">Productos</dt>
          <dd className="text-right text-slate-900">
            {pedido.items.length} {pedido.items.length === 1 ? 'producto' : 'productos'} · {bultos}{' '}
            {bultos === 1 ? 'bulto' : 'bultos'}
          </dd>
        </div>
        <div className="flex justify-between gap-4 p-4">
          <dt className="text-slate-600">Total</dt>
          <dd className="text-right text-xl font-semibold text-slate-900 tabular-nums">
            {formatearMoneda(pedido.total)}
          </dd>
        </div>
      </dl>

      {pedido.puede_modificar && (
        <p className="rounded-lg bg-sky-50 p-4 text-sm text-sky-900 ring-1 ring-sky-200">
          {textos.modificable} {formatearFechaHora(pedido.corte)}.
        </p>
      )}

      <div className="flex flex-col gap-3 sm:flex-row">
        <Link to={textos.detalle(pedido.id)} className={enlacePrimario}>
          Ver el pedido
        </Link>
        <Link to={textos.otro.ruta} className={enlaceSecundario}>
          {textos.otro.texto}
        </Link>
      </div>
    </div>
  )
}

/**
 * Confirmación de un pedido recién creado (#62): número, fecha de entrega, total real
 * (calculado por el servidor, RN-08) y hasta cuándo se puede modificar. La usan el
 * CLIENTE y la distribuidora cuando carga un pedido a nombre de un cliente (HU-11).
 *
 * Recibe el pedido desde el carrito; si se recarga la página, lo pide por el id de la URL.
 */
export function ConfirmacionPage({ perspectiva = 'cliente' }: Props) {
  const { id } = useParams()
  const { state } = useLocation() as { state: EstadoConfirmacion | null }
  const pedido = usePedido(Number(id))

  return (
    <section className="mx-auto max-w-xl p-4 sm:p-6">
      {pedido.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando el pedido…
        </p>
      ) : pedido.isError ? (
        <div
          role="alert"
          className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
        >
          <p>{traducirError(pedido.error).mensaje}</p>
          <Button variante="secundario" className="mt-3" onClick={() => pedido.refetch()}>
            Reintentar
          </Button>
        </div>
      ) : (
        <Resumen
          pedido={pedido.data}
          fechaEsperada={state?.fechaEsperada}
          perspectiva={perspectiva}
        />
      )}
    </section>
  )
}
