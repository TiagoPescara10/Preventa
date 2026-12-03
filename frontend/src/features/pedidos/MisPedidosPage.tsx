import { Link, useSearchParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import { formatearFecha, formatearMoneda } from '../../lib/format'
import type { EstadoPedido, PedidoResumen } from '../../types/pedido'
import { esEstadoPedido, ESTADOS_PEDIDO, NOMBRE_ESTADO } from './estados'
import { EtiquetaEstadoPedido } from './EtiquetaEstadoPedido'
import { usePedidos } from './queries'

const chip =
  'shrink-0 min-h-11 sm:min-h-0 rounded-full px-3 py-1.5 text-sm font-medium whitespace-nowrap ring-1 ' +
  'focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none'

const enlaceBoton =
  'inline-flex min-h-11 sm:min-h-0 items-center rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700'

/** Filtro por estado con chips (en el celular se deslizan de costado). */
function FiltroEstado({
  estado,
  onCambiar,
}: {
  estado: EstadoPedido | null
  onCambiar: (estado: EstadoPedido | null) => void
}) {
  const opciones: { valor: EstadoPedido | null; texto: string }[] = [
    { valor: null, texto: 'Todos' },
    ...ESTADOS_PEDIDO.map((e) => ({ valor: e, texto: NOMBRE_ESTADO[e] })),
  ]
  return (
    <div
      role="group"
      aria-label="Filtrar por estado"
      className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0"
    >
      {opciones.map(({ valor, texto }) => {
        const activa = estado === valor
        return (
          <button
            key={valor ?? 'todos'}
            type="button"
            aria-pressed={activa}
            onClick={() => onCambiar(valor)}
            className={`${chip} ${
              activa
                ? 'bg-slate-900 text-white ring-slate-900'
                : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'
            }`}
          >
            {texto}
          </button>
        )
      })}
    </div>
  )
}

function TarjetaPedido({ pedido }: { pedido: PedidoResumen }) {
  const productos = pedido.cantidad_items
  return (
    <Link
      to={`/mis-pedidos/${pedido.id}`}
      className="block rounded-lg bg-white p-4 ring-1 ring-slate-200 hover:ring-slate-400 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none"
    >
      <article aria-label={`Pedido ${pedido.numero}`} className="space-y-2">
        <div className="flex items-center justify-between gap-2">
          <p className="text-lg font-semibold text-slate-900">{pedido.numero}</p>
          <EtiquetaEstadoPedido estado={pedido.estado} />
        </div>
        <p className="text-sm text-slate-600">
          Entrega: <span className="text-slate-900">{formatearFecha(pedido.fecha_entrega)}</span>
        </p>
        <div className="flex items-end justify-between gap-2">
          <p className="text-sm text-slate-600">
            {productos} {productos === 1 ? 'producto' : 'productos'}
          </p>
          <p className="text-lg font-semibold text-slate-900 tabular-nums">
            {formatearMoneda(pedido.total)}
          </p>
        </div>
      </article>
    </Link>
  )
}

/**
 * Mis pedidos (HU-10): los del comercio del CLIENTE, del más nuevo al más viejo (RN-12
 * lo filtra el backend). Filtro por estado guardado en la URL (?estado=), así al volver
 * del detalle se mantiene.
 */
export function MisPedidosPage() {
  const [params, setParams] = useSearchParams()
  const crudo = params.get('estado')
  const estado = esEstadoPedido(crudo) ? crudo : null
  const consulta = usePedidos({ estado: estado ?? undefined })
  const pedidos = consulta.data?.pages.flatMap((p) => p.results) ?? []
  const total = consulta.data?.pages[0]?.count ?? 0

  function cambiarEstado(nuevo: EstadoPedido | null) {
    setParams(nuevo ? { estado: nuevo } : {}, { replace: true })
  }

  let contenido
  if (consulta.isError && !consulta.data) {
    contenido = (
      <div
        role="alert"
        className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
      >
        <p>{traducirError(consulta.error).mensaje}</p>
        <Button variante="secundario" className="mt-3" onClick={() => consulta.refetch()}>
          Reintentar
        </Button>
      </div>
    )
  } else if (consulta.isPending) {
    contenido = (
      <p role="status" className="flex items-center gap-2 text-slate-600">
        <Spinner /> Cargando pedidos…
      </p>
    )
  } else if (pedidos.length === 0) {
    contenido = estado ? (
      <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
        <p className="font-medium text-slate-900">
          No tenés pedidos en estado «{NOMBRE_ESTADO[estado]}»
        </p>
        <Button variante="secundario" className="mt-3" onClick={() => cambiarEstado(null)}>
          Ver todos los pedidos
        </Button>
      </div>
    ) : (
      <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
        <p className="font-medium text-slate-900">Todavía no hiciste pedidos</p>
        <p className="mt-1 text-sm text-slate-600">Armá tu primer pedido desde el catálogo.</p>
        <Link to="/catalogo" className={`mt-3 ${enlaceBoton}`}>
          Ir al catálogo
        </Link>
      </div>
    )
  } else {
    contenido = (
      <>
        <p aria-live="polite" className="text-sm text-slate-600">
          {total === 1 ? '1 pedido' : `${total.toLocaleString('es-AR')} pedidos`}
        </p>
        <ul
          aria-label="Pedidos"
          aria-busy={consulta.isFetching}
          className="grid gap-3 sm:grid-cols-2"
        >
          {pedidos.map((pedido) => (
            <li key={pedido.id}>
              <TarjetaPedido pedido={pedido} />
            </li>
          ))}
        </ul>
        {consulta.hasNextPage && (
          <div className="flex flex-col items-center gap-2">
            <p className="text-sm text-slate-600">
              Mostrando {pedidos.length} de {total}
            </p>
            <Button
              variante="secundario"
              className="flex w-full items-center justify-center gap-2 sm:w-auto"
              onClick={() => consulta.fetchNextPage()}
              disabled={consulta.isFetchingNextPage}
            >
              {consulta.isFetchingNextPage && <Spinner />}
              Cargar más pedidos
            </Button>
            {consulta.isFetchNextPageError && (
              <p role="alert" className="text-sm text-red-700">
                No se pudieron cargar más pedidos. Intentá de nuevo.
              </p>
            )}
          </div>
        )}
      </>
    )
  }

  return (
    <section className="mx-auto max-w-3xl space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold text-slate-900">Mis pedidos</h1>
      <FiltroEstado estado={estado} onCambiar={cambiarEstado} />
      {contenido}
    </section>
  )
}
