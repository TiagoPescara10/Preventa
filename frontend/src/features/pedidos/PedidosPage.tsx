import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { Paginacion } from '../../components/ui/Paginacion'
import { Spinner } from '../../components/ui/Spinner'
import { useDebounce } from '../../hooks/useDebounce'
import { traducirError } from '../../lib/errores'
import { formatearDiaCorto, formatearMoneda } from '../../lib/format'
import { useCliente } from '../clientes/queries'
import { useZonas } from '../zonas/queries'
import { ESTADOS_PEDIDO, NOMBRE_ESTADO } from './estados'
import { EtiquetaEstadoPedido } from './EtiquetaEstadoPedido'
import { conFiltro, estadoDeUrl, fechaDeUrl, idDeUrl } from './filtrosUrl'
import { useTablaPedidos } from './queries'

const TAMANIO_PAGINA = 20

const enlaceBoton =
  'inline-flex min-h-11 sm:min-h-0 w-full items-center justify-center rounded-md bg-slate-900 px-4 py-2.5 ' +
  'text-sm ' +
  'font-medium text-white hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-slate-900 ' +
  'focus-visible:ring-offset-2 focus-visible:outline-none sm:w-auto'

const etiqueta = 'mb-1 block text-sm font-medium text-slate-800'

type Filtro = 'search' | 'zona' | 'cliente' | 'estado' | 'fecha_desde' | 'fecha_hasta' | 'page'

/** Chip del comercio elegido (?cliente=), con su nombre y una cruz para sacarlo. */
function ChipComercio({ id, onQuitar }: { id: number; onQuitar: () => void }) {
  const cliente = useCliente(id)
  const nombre = cliente.data?.nombre_fantasia ?? `Comercio ${id}`
  return (
    <p className="inline-flex items-center gap-2 rounded-full bg-slate-900 py-1 pr-1 pl-3 text-sm text-white">
      Comercio: {nombre}
      <button
        type="button"
        onClick={onQuitar}
        aria-label={`Quitar el filtro de ${nombre}`}
        className="rounded-full px-2 py-0.5 hover:bg-white/20 focus-visible:ring-2 focus-visible:ring-white focus-visible:outline-none"
      >
        ✕
      </button>
    </p>
  )
}

/**
 * Pedidos de ADMIN y OPERADOR: el listado completo con búsqueda, zona, comercio, estado y
 * rango de fechas de entrega, todo guardado en la URL (así al volver del detalle se
 * mantiene). Cada fila lleva a /pedidos/:id. El comercio se elige desde una fila
 * («Ver solo los de este comercio») y queda como chip.
 */
export function PedidosPage() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const zonas = useZonas({})

  const zona = idDeUrl(params.get('zona'))
  const cliente = idDeUrl(params.get('cliente'))
  const estado = estadoDeUrl(params.get('estado'))
  const desde = fechaDeUrl(params.get('fecha_desde'))
  const hasta = fechaDeUrl(params.get('fecha_hasta'))
  const pagina = idDeUrl(params.get('page')) ?? 1
  const rangoInvalido = Boolean(desde && hasta && desde > hasta)

  // La búsqueda se escribe acá y pasa a la URL cuando se deja de tipear.
  const [busqueda, setBusqueda] = useState(params.get('search') ?? '')
  const busquedaDemorada = useDebounce(busqueda.trim(), 300)
  const enUrl = params.get('search') ?? ''
  useEffect(() => {
    setParams(
      (actuales) =>
        (actuales.get('search') ?? '') === busquedaDemorada
          ? actuales
          : conFiltro(actuales, 'search', busquedaDemorada),
      { replace: true },
    )
  }, [busquedaDemorada, setParams])

  const consulta = useTablaPedidos(
    {
      search: enUrl || undefined,
      zona,
      cliente,
      estado,
      fecha_desde: desde,
      fecha_hasta: hasta,
      page: pagina,
    },
    !rangoInvalido,
  )

  function filtrar(nombre: Filtro, valor: string | number | undefined) {
    setParams(conFiltro(params, nombre, valor), { replace: nombre !== 'page' })
  }

  function limpiar() {
    setBusqueda('')
    setParams(new URLSearchParams(), { replace: true })
  }

  const pedidos = consulta.data?.results ?? []
  const hayFiltros = Boolean(enUrl || zona || cliente || estado || desde || hasta)
  // Página que quedó fuera de rango (por ejemplo, un enlace viejo): el backend da 404.
  const fueraDeRango = consulta.isError && traducirError(consulta.error).status === 404

  let contenido
  if (rangoInvalido) {
    contenido = null
  } else if (consulta.isPending) {
    contenido = (
      <p role="status" className="flex items-center gap-2 text-slate-600">
        <Spinner /> Cargando pedidos…
      </p>
    )
  } else if (fueraDeRango) {
    contenido = (
      <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
        <p className="text-slate-700">Esa página ya no existe.</p>
        <Button variante="secundario" className="mt-3" onClick={() => filtrar('page', undefined)}>
          Ir a la primera página
        </Button>
      </div>
    )
  } else if (consulta.isError && !consulta.data) {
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
  } else if (pedidos.length === 0) {
    contenido = (
      <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
        <p className="text-slate-700">
          {hayFiltros
            ? 'No hay pedidos que coincidan con los filtros.'
            : 'Todavía no hay pedidos cargados.'}
        </p>
        {hayFiltros && (
          <Button variante="secundario" className="mt-3" onClick={limpiar}>
            Limpiar filtros
          </Button>
        )}
      </div>
    )
  } else {
    contenido = (
      <>
        <div
          role="region"
          aria-label="Listado de pedidos"
          tabIndex={0}
          className="relative overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none"
        >
          <table className="w-full min-w-[44rem] text-left text-sm" aria-busy={consulta.isFetching}>
            <caption className="sr-only">Pedidos</caption>
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                {['Número', 'Entrega', 'Comercio', 'Zona', 'Estado'].map((titulo) => (
                  <th key={titulo} scope="col" className="px-4 py-3 font-medium">
                    {titulo}
                  </th>
                ))}
                <th scope="col" className="px-4 py-3 text-right font-medium">
                  Total
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {pedidos.map((p) => (
                <tr
                  key={p.id}
                  aria-label={`Pedido ${p.numero}`}
                  className="cursor-pointer hover:bg-slate-50"
                  // Toda la fila lleva al detalle; con teclado, el enlace del número.
                  onClick={(e) => {
                    if (!(e.target as HTMLElement).closest('a, button')) {
                      void navigate(`/pedidos/${p.id}`)
                    }
                  }}
                >
                  <td className="px-4 py-3 font-medium whitespace-nowrap">
                    <Link
                      to={`/pedidos/${p.id}`}
                      className="text-slate-900 underline-offset-2 hover:underline"
                    >
                      {p.numero}
                    </Link>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap text-slate-700">
                    {formatearDiaCorto(p.fecha_entrega)}
                  </td>
                  <td className="px-4 py-3">
                    <span className="text-slate-900">{p.comercio}</span>
                    {cliente !== p.cliente && (
                      <button
                        type="button"
                        onClick={() => filtrar('cliente', p.cliente)}
                        aria-label={`Ver sus pedidos: ${p.comercio}`}
                        className="-my-3.5 ml-2 inline-flex rounded px-1 py-3.5 text-xs text-slate-600 underline hover:text-slate-900 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none"
                      >
                        Ver sus pedidos
                      </button>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-700">{p.zona}</td>
                  <td className="px-4 py-3">
                    <EtiquetaEstadoPedido estado={p.estado} />
                  </td>
                  <td className="px-4 py-3 text-right font-medium whitespace-nowrap text-slate-900 tabular-nums">
                    {formatearMoneda(p.total)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Paginacion
          pagina={pagina}
          total={consulta.data?.count ?? 0}
          tamanioPagina={TAMANIO_PAGINA}
          hayAnterior={Boolean(consulta.data?.previous)}
          haySiguiente={Boolean(consulta.data?.next)}
          ocupado={consulta.isFetching}
          onCambiar={(nueva) => filtrar('page', nueva > 1 ? nueva : undefined)}
        />
      </>
    )
  }

  return (
    <section className="mx-auto max-w-6xl space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Pedidos</h1>
        <Link to="/pedidos/nuevo" className={enlaceBoton}>
          <span aria-hidden="true" className="mr-1">
            +
          </span>
          Nuevo pedido
        </Link>
      </div>

      <div role="search" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div className="sm:col-span-2 lg:col-span-1">
          <label htmlFor="pedidos-busqueda" className={etiqueta}>
            Buscar
          </label>
          <input
            id="pedidos-busqueda"
            type="search"
            placeholder="Número o comercio"
            className={estiloControl}
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="pedidos-zona" className={etiqueta}>
            Zona
          </label>
          <select
            id="pedidos-zona"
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
        <div>
          <label htmlFor="pedidos-estado" className={etiqueta}>
            Estado
          </label>
          <select
            id="pedidos-estado"
            className={estiloControl}
            value={estado ?? ''}
            onChange={(e) => filtrar('estado', estadoDeUrl(e.target.value))}
          >
            <option value="">Todos</option>
            {ESTADOS_PEDIDO.map((e) => (
              <option key={e} value={e}>
                {NOMBRE_ESTADO[e]}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="pedidos-desde" className={etiqueta}>
            Entrega desde
          </label>
          <input
            id="pedidos-desde"
            type="date"
            className={estiloControl}
            value={desde ?? ''}
            max={hasta}
            onChange={(e) => filtrar('fecha_desde', fechaDeUrl(e.target.value))}
          />
        </div>
        <div>
          <label htmlFor="pedidos-hasta" className={etiqueta}>
            Entrega hasta
          </label>
          <input
            id="pedidos-hasta"
            type="date"
            className={estiloControl}
            value={hasta ?? ''}
            min={desde}
            aria-invalid={rangoInvalido}
            aria-describedby={rangoInvalido ? 'pedidos-rango-error' : undefined}
            onChange={(e) => filtrar('fecha_hasta', fechaDeUrl(e.target.value))}
          />
          {rangoInvalido && (
            <p id="pedidos-rango-error" role="alert" className="mt-1 text-sm text-red-700">
              La fecha hasta no puede ser anterior a la fecha desde.
            </p>
          )}
        </div>
      </div>

      {(cliente || hayFiltros) && (
        <div className="flex flex-wrap items-center gap-2">
          {cliente && <ChipComercio id={cliente} onQuitar={() => filtrar('cliente', undefined)} />}
          {hayFiltros && (
            <Button variante="secundario" className="px-3 py-1.5" onClick={limpiar}>
              Limpiar filtros
            </Button>
          )}
        </div>
      )}

      {contenido}
    </section>
  )
}
