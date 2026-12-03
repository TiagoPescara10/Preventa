import { Link, useSearchParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import { formatearDiaCorto, formatearMoneda } from '../../lib/format'
import type { ClienteSinPedido, EstadoPedido, Panel } from '../../types/pedido'
import { ESTADOS_PEDIDO, NOMBRE_ESTADO } from '../pedidos/estados'
import { conFiltro, estadoDeUrl, fechaDeUrl, idDeUrl } from '../pedidos/filtrosUrl'
import { usePanel } from '../pedidos/queries'
import { useZonas } from '../zonas/queries'
import { TablaPanel } from './TablaPanel'

const chip =
  'shrink-0 rounded-full px-3 py-1.5 text-sm font-medium whitespace-nowrap ring-1 ' +
  'focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none'

const enlaceSecundario =
  'inline-flex items-center justify-center rounded-md bg-white px-4 py-2 text-sm font-medium ' +
  'text-slate-900 ring-1 ring-slate-300 hover:bg-slate-50 focus-visible:ring-2 ' +
  'focus-visible:ring-slate-900 focus-visible:outline-none'

function Indicadores({ panel }: { panel: Panel }) {
  const tarjetas = [
    { titulo: 'Pedidos', valor: panel.cantidad_pedidos.toLocaleString('es-AR') },
    { titulo: 'Monto total', valor: formatearMoneda(panel.monto_total) },
    { titulo: 'Bultos a preparar', valor: panel.bultos.toLocaleString('es-AR') },
  ]
  return (
    <section aria-labelledby="indicadores-titulo" className="space-y-2">
      <h2 id="indicadores-titulo" className="sr-only">
        Indicadores
      </h2>
      <dl className="grid gap-3 sm:grid-cols-3">
        {tarjetas.map(({ titulo, valor }) => (
          <div key={titulo} className="rounded-lg bg-white p-4 ring-1 ring-slate-200">
            <dt className="text-sm text-slate-600">{titulo}</dt>
            <dd className="mt-1 text-2xl font-semibold text-slate-900 tabular-nums">{valor}</dd>
          </div>
        ))}
      </dl>
      <p className="text-xs text-slate-500">
        Sin contar cancelados ni no entregados
        {panel.estado ? `; solo los pedidos «${NOMBRE_ESTADO[panel.estado]}»` : ''}.
      </p>
    </section>
  )
}

/** Cantidad de pedidos por estado; cada chip filtra la tabla (y los indicadores). */
function ChipsEstado({
  porEstado,
  estado,
  onCambiar,
}: {
  porEstado: Record<EstadoPedido, number>
  estado: EstadoPedido | undefined
  onCambiar: (estado: EstadoPedido | undefined) => void
}) {
  const total = ESTADOS_PEDIDO.reduce((suma, e) => suma + porEstado[e], 0)
  const opciones: { valor: EstadoPedido | undefined; texto: string; cantidad: number }[] = [
    { valor: undefined, texto: 'Todos', cantidad: total },
    ...ESTADOS_PEDIDO.map((e) => ({ valor: e, texto: NOMBRE_ESTADO[e], cantidad: porEstado[e] })),
  ]
  return (
    <div
      role="group"
      aria-label="Filtrar por estado"
      className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0"
    >
      {opciones.map(({ valor, texto, cantidad }) => {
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
            {texto} <span className="tabular-nums">{cantidad}</span>
          </button>
        )
      })}
    </div>
  )
}

/** Un teléfono como lo entiende `tel:`: solo dígitos y el + inicial. */
function paraLlamar(telefono: string): string {
  return telefono.replace(/[^\d+]/g, '')
}

function ClientesSinPedido({ clientes }: { clientes: ClienteSinPedido[] }) {
  return (
    <section aria-labelledby="sin-pedido-titulo" className="space-y-3">
      <h2 id="sin-pedido-titulo" className="text-lg font-semibold text-slate-900">
        Todavía no pidieron ({clientes.length})
      </h2>
      {clientes.length === 0 ? (
        <p className="rounded-lg bg-white p-4 text-slate-600 ring-1 ring-slate-200">
          Todos los comercios activos ya pidieron para este reparto.
        </p>
      ) : (
        <ul
          aria-label="Comercios sin pedido"
          className="divide-y divide-slate-100 rounded-lg bg-white ring-1 ring-slate-200"
        >
          {clientes.map((c) => (
            <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 p-4">
              <div className="min-w-0">
                <p className="font-medium text-slate-900">{c.nombre_fantasia}</p>
                <p className="text-sm text-slate-600">{c.zona}</p>
              </div>
              <a
                href={`tel:${paraLlamar(c.telefono)}`}
                aria-label={`Llamar a ${c.nombre_fantasia} (${c.telefono})`}
                className={enlaceSecundario}
              >
                <span aria-hidden="true" className="mr-1.5">
                  📞
                </span>
                {c.telefono}
              </a>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/**
 * Panel de pedidos del día (HU-15) para ADMIN y OPERADOR: la fecha de reparto bien a la
 * vista, filtros de zona y estado guardados en la URL (?fecha=, ?zona=, ?estado=),
 * indicadores, cantidad por estado, la tabla de pedidos con sus acciones de estado
 * (HU-13) y los comercios que todavía no pidieron. Sin ?fecha= muestra la que elige el
 * backend: el próximo reparto.
 */
export function PanelPage() {
  const [params, setParams] = useSearchParams()
  const fechaElegida = fechaDeUrl(params.get('fecha'))
  const zona = idDeUrl(params.get('zona'))
  const estado = estadoDeUrl(params.get('estado'))
  const panel = usePanel({ fecha: fechaElegida, zona, estado })
  const zonas = useZonas({})
  // Sin fecha en la URL, la del backend. Mientras carga otra, la elegida manda.
  const fecha = fechaElegida ?? panel.data?.fecha

  function filtrar(nombre: 'fecha' | 'zona' | 'estado', valor: string | number | undefined) {
    setParams(conFiltro(params, nombre, valor), { replace: true })
  }

  const consolidado = new URLSearchParams()
  if (fecha) consolidado.set('fecha', fecha)
  if (zona) consolidado.set('zona', String(zona))

  return (
    <section className="mx-auto max-w-6xl space-y-5 p-4 sm:p-6">
      <div className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-sm font-medium text-slate-500">Panel de pedidos</h1>
            <h2 aria-live="polite" className="text-2xl font-semibold text-slate-900 sm:text-3xl">
              {fecha ? `Reparto del ${formatearDiaCorto(fecha)}` : 'Buscando el próximo reparto…'}
            </h2>
          </div>
          <Link to={`/panel/consolidado?${consolidado}`} className={enlaceSecundario}>
            Consolidado
          </Link>
        </div>

        <div role="search" className="grid gap-3 sm:grid-cols-[auto_1fr_auto] sm:items-end">
          <div>
            <label htmlFor="panel-fecha" className="mb-1 block text-sm font-medium text-slate-800">
              Fecha de entrega
            </label>
            <input
              id="panel-fecha"
              type="date"
              className={estiloControl}
              value={fecha ?? ''}
              onChange={(e) => filtrar('fecha', fechaDeUrl(e.target.value))}
            />
          </div>
          <div>
            <label htmlFor="panel-zona" className="mb-1 block text-sm font-medium text-slate-800">
              Zona
            </label>
            <select
              id="panel-zona"
              className={estiloControl}
              value={zona ? String(zona) : ''}
              onChange={(e) => filtrar('zona', idDeUrl(e.target.value))}
            >
              <option value="">Todas</option>
              {(zonas.data ?? []).map((z) => (
                <option key={z.id} value={String(z.id)}>
                  {z.activo ? z.nombre : `${z.nombre} (inactiva)`}
                </option>
              ))}
            </select>
          </div>
          {fechaElegida && (
            <Button variante="secundario" onClick={() => filtrar('fecha', undefined)}>
              Ir al próximo reparto
            </Button>
          )}
        </div>
      </div>

      {panel.isError && !panel.data ? (
        <div
          role="alert"
          className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
        >
          <p>{traducirError(panel.error).mensaje}</p>
          <Button variante="secundario" className="mt-3" onClick={() => panel.refetch()}>
            Reintentar
          </Button>
        </div>
      ) : !panel.data || !fecha ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando el panel…
        </p>
      ) : (
        <>
          <Indicadores panel={panel.data} />
          <section aria-labelledby="pedidos-titulo" className="space-y-3">
            <h2 id="pedidos-titulo" className="text-lg font-semibold text-slate-900">
              Pedidos
            </h2>
            <ChipsEstado
              porEstado={panel.data.por_estado}
              estado={estado}
              onCambiar={(nuevo) => filtrar('estado', nuevo)}
            />
            <TablaPanel fecha={fecha} zona={zona} estado={estado} />
          </section>
          <ClientesSinPedido clientes={panel.data.clientes_sin_pedido} />
        </>
      )}
    </section>
  )
}
