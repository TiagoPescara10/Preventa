import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { pedidosQueNoPuedenCambiar } from '../../api/pedidos'
import { Button } from '../../components/ui/Button'
import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { Paginacion } from '../../components/ui/Paginacion'
import { Spinner } from '../../components/ui/Spinner'
import { estiloSeleccionado, focoSobreMarino } from '../../components/ui/estilos'
import { usePaginaSegunFiltros } from '../../hooks/usePaginaSegunFiltros'
import { traducirError } from '../../lib/errores'
import { formatearMoneda } from '../../lib/format'
import { notificar } from '../../lib/notificaciones'
import type { EstadoPedido, PedidoQueNoPuedeCambiar, PedidoResumen } from '../../types/pedido'
import { AccionesEstado } from '../pedidos/AccionesEstado'
import { NOMBRE_ESTADO, PASOS, type Paso, SIGUIENTES_PASOS } from '../pedidos/estados'
import { EtiquetaEstadoPedido } from '../pedidos/EtiquetaEstadoPedido'
import { useCambiarEstadoMasivo, useTablaPedidos } from '../pedidos/queries'

export const TAMANIO_PAGINA_PANEL = 50

interface Props {
  fecha: string
  zona?: number
  estado?: EstadoPedido
}

/** Los pedidos que rechazó el último cambio en lote (409), con el estado al que no pudieron. */
interface Rechazo {
  destino: EstadoPedido
  mensaje: string
  pedidos: Map<number, PedidoQueNoPuedeCambiar>
}

function plural(cantidad: number, singular: string, plural: string) {
  return `${cantidad} ${cantidad === 1 ? singular : plural}`
}

/** Casilla de "todos": marcada, vacía o a medias (indeterminate solo se pone por JS). */
/**
 * Área táctil de 44 px alrededor de cada casilla (la casilla sigue de 16 px): el margen
 * negativo compensa el padding, así la fila no crece.
 */
const AREA_CASILLA = '-m-3.5 inline-flex size-11 cursor-pointer items-center justify-center'

function CasillaTodos({
  marcada,
  aMedias,
  onCambiar,
}: {
  marcada: boolean
  aMedias: boolean
  onCambiar: (marcada: boolean) => void
}) {
  const ref = useRef<HTMLInputElement>(null)
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = aMedias
  }, [aMedias])
  return (
    <label className={AREA_CASILLA}>
      <input
        ref={ref}
        type="checkbox"
        className="size-4 accent-slate-900"
        aria-label="Seleccionar todos los pedidos de la página"
        checked={marcada}
        onChange={(e) => onCambiar(e.target.checked)}
      />
    </label>
  )
}

/**
 * Tabla de pedidos del panel: el listado de pedidos con la fecha, zona y estado del panel
 * (no se repite en el backend). Selección múltiple con casillas, acción por fila con el
 * siguiente paso y acciones en lote con confirmación. Si el lote da 409 (todo o nada),
 * marca los pedidos que no pudieron con su estado actual.
 *
 * En el celular la tabla se desliza de costado dentro de su caja.
 */
export function TablaPanel({ fecha, zona, estado }: Props) {
  const claveFiltros = `${fecha}|${zona ?? ''}|${estado ?? ''}`
  const [pagina, setPagina] = usePaginaSegunFiltros(claveFiltros)
  const consulta = useTablaPedidos({
    fecha_desde: fecha,
    fecha_hasta: fecha,
    zona,
    estado,
    page: pagina,
    page_size: TAMANIO_PAGINA_PANEL,
  })
  const masivo = useCambiarEstadoMasivo()

  // La selección y los rechazos son de la página a la vista: se limpian al cambiarla.
  const claveVista = `${claveFiltros}|${pagina}`
  const [vista, setVista] = useState(claveVista)
  const [seleccion, setSeleccion] = useState<Set<number>>(new Set())
  const [rechazo, setRechazo] = useState<Rechazo | null>(null)
  const [confirmando, setConfirmando] = useState<Paso | null>(null)
  if (vista !== claveVista) {
    setVista(claveVista)
    setSeleccion(new Set())
    setRechazo(null)
  }

  const pedidos = consulta.data?.results ?? []
  const seleccionados = pedidos.filter((p) => seleccion.has(p.id))
  const todosMarcados = pedidos.length > 0 && seleccionados.length === pedidos.length
  // Solo las acciones que le sirven a algún seleccionado (el backend igual valida todo).
  const pasosEnLote = PASOS.filter((paso) =>
    seleccionados.some((p) => SIGUIENTES_PASOS[p.estado].some((s) => s.estado === paso.estado)),
  )

  function alternar(id: number, marcada: boolean) {
    const nueva = new Set(seleccion)
    if (marcada) nueva.add(id)
    else nueva.delete(id)
    setSeleccion(nueva)
  }

  function aplicarEnLote(paso: Paso) {
    const ids = seleccionados.map((p) => p.id)
    masivo.mutate(
      { ids, estado: paso.estado },
      {
        onSuccess: () => {
          notificar.exito(
            `${plural(ids.length, 'pedido pasó', 'pedidos pasaron')} a «${NOMBRE_ESTADO[paso.estado]}»`,
          )
          setSeleccion(new Set())
          setRechazo(null)
          cerrarDialogo()
        },
        onError: (error) => {
          const fallidos = pedidosQueNoPuedenCambiar(error)
          if (fallidos.length === 0) return // se muestra dentro del diálogo
          setRechazo({
            destino: paso.estado,
            mensaje: traducirError(error).mensaje,
            pedidos: new Map(fallidos.map((f) => [f.id, f])),
          })
          cerrarDialogo()
        },
      },
    )
  }

  function cerrarDialogo() {
    setConfirmando(null)
    masivo.reset()
  }

  function quitarRechazados() {
    if (!rechazo) return
    setSeleccion(new Set([...seleccion].filter((id) => !rechazo.pedidos.has(id))))
    setRechazo(null)
  }

  if (consulta.isPending) {
    return (
      <p role="status" className="flex items-center gap-2 text-slate-600">
        <Spinner /> Cargando pedidos…
      </p>
    )
  }
  if (consulta.isError && !consulta.data) {
    return (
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
  }
  if (pedidos.length === 0) {
    return (
      <p className="rounded-lg bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
        {estado
          ? `No hay pedidos en estado «${NOMBRE_ESTADO[estado]}» para este reparto.`
          : 'Todavía no hay pedidos para este reparto.'}
      </p>
    )
  }

  const total = consulta.data?.count ?? 0

  return (
    <div className="space-y-3">
      {seleccionados.length > 0 && (
        <div
          role="region"
          aria-label="Acciones en lote"
          className={`flex flex-wrap items-center gap-2 rounded-lg p-3 ${estiloSeleccionado}`}
        >
          <p className="mr-auto text-sm font-medium" aria-live="polite">
            {plural(seleccionados.length, 'seleccionado', 'seleccionados')}
          </p>
          {pasosEnLote.map((paso) => (
            <Button
              key={paso.estado}
              variante="secundario"
              sobreFondoOscuro
              className="px-3 py-1.5"
              onClick={() => setConfirmando(paso)}
            >
              {paso.texto}
            </Button>
          ))}
          {/* Botón propio: las clases del secundario (fondo blanco) le ganan a las de acá. */}
          <button
            type="button"
            className={`min-h-11 rounded-md px-3 py-1.5 text-sm font-medium text-white ring-1 ring-white/60 hover:bg-white/10 sm:min-h-0 ${focoSobreMarino}`}
            onClick={() => setSeleccion(new Set())}
          >
            Quitar selección
          </button>
        </div>
      )}

      {rechazo && (
        <div
          role="alert"
          className="space-y-2 rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
        >
          <p>{rechazo.mensaje}</p>
          <div className="flex flex-wrap gap-2">
            <Button variante="secundario" className="px-3 py-1.5" onClick={quitarRechazados}>
              Quitar de la selección los que no pueden
            </Button>
            <Button variante="secundario" className="px-3 py-1.5" onClick={() => setRechazo(null)}>
              Cerrar aviso
            </Button>
          </div>
        </div>
      )}

      <div
        role="region"
        aria-label="Pedidos del reparto"
        tabIndex={0}
        className="relative overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none"
      >
        <table className="w-full min-w-[46rem] text-left text-sm" aria-busy={consulta.isFetching}>
          <caption className="sr-only">Pedidos del reparto</caption>
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th scope="col" className="w-10 px-4 py-3">
                <CasillaTodos
                  marcada={todosMarcados}
                  aMedias={seleccionados.length > 0 && !todosMarcados}
                  onCambiar={(marcada) =>
                    setSeleccion(marcada ? new Set(pedidos.map((p) => p.id)) : new Set())
                  }
                />
              </th>
              {['Número', 'Comercio', 'Zona', 'Estado'].map((titulo) => (
                <th key={titulo} scope="col" className="px-4 py-3 font-medium">
                  {titulo}
                </th>
              ))}
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Total
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                <span className="sr-only">Acciones</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">
            {pedidos.map((pedido) => (
              <FilaPedido
                key={pedido.id}
                pedido={pedido}
                marcada={seleccion.has(pedido.id)}
                onMarcar={(marcada) => alternar(pedido.id, marcada)}
                rechazado={rechazo?.pedidos.get(pedido.id)}
                destinoRechazado={rechazo?.destino}
              />
            ))}
          </tbody>
        </table>
      </div>

      {total > TAMANIO_PAGINA_PANEL && (
        <Paginacion
          pagina={pagina}
          total={total}
          tamanioPagina={TAMANIO_PAGINA_PANEL}
          hayAnterior={Boolean(consulta.data?.previous)}
          haySiguiente={Boolean(consulta.data?.next)}
          ocupado={consulta.isFetching}
          onCambiar={setPagina}
        />
      )}

      {confirmando && (
        <DialogoConfirmacion
          titulo={`¿Pasar ${plural(seleccionados.length, 'pedido', 'pedidos')} a «${NOMBRE_ESTADO[confirmando.estado]}»?`}
          textoConfirmar={confirmando.texto}
          variante={confirmando.confirmar ? 'peligro' : 'primario'}
          pendiente={masivo.isPending}
          error={masivo.isError ? traducirError(masivo.error).mensaje : null}
          onConfirmar={() => aplicarEnLote(confirmando)}
          onCerrar={cerrarDialogo}
        >
          <p>
            {seleccionados.map((p) => p.numero).join(', ')}. Se cambian todos o ninguno: si alguno
            no puede, no se cambia ninguno y se marcan en la tabla.
          </p>
          {confirmando.confirmar && (
            <p className="mt-2">El stock de sus productos vuelve al depósito.</p>
          )}
        </DialogoConfirmacion>
      )}
    </div>
  )
}

function FilaPedido({
  pedido,
  marcada,
  onMarcar,
  rechazado,
  destinoRechazado,
}: {
  pedido: PedidoResumen
  marcada: boolean
  onMarcar: (marcada: boolean) => void
  rechazado?: PedidoQueNoPuedeCambiar
  destinoRechazado?: EstadoPedido
}) {
  const idAviso = `rechazo-${pedido.id}`
  return (
    <tr
      aria-label={`Pedido ${pedido.numero}`}
      aria-describedby={rechazado ? idAviso : undefined}
      className={rechazado ? 'bg-red-50' : marcada ? 'bg-slate-50' : undefined}
    >
      <td className="px-4 py-3">
        <label className={AREA_CASILLA}>
          <input
            type="checkbox"
            className="size-4 accent-slate-900"
            aria-label={`Seleccionar ${pedido.numero}`}
            checked={marcada}
            onChange={(e) => onMarcar(e.target.checked)}
          />
        </label>
      </td>
      <td className="px-4 py-3 font-medium whitespace-nowrap">
        <Link
          to={`/pedidos/${pedido.id}`}
          className="text-slate-900 underline-offset-2 hover:underline"
        >
          {pedido.numero}
        </Link>
      </td>
      <td className="px-4 py-3 text-slate-900">{pedido.comercio}</td>
      <td className="px-4 py-3 text-slate-700">{pedido.zona}</td>
      <td className="px-4 py-3">
        <EtiquetaEstadoPedido estado={pedido.estado} />
        {rechazado && destinoRechazado && (
          <p id={idAviso} className="mt-1 text-xs font-medium text-red-700">
            No puede pasar a «{NOMBRE_ESTADO[destinoRechazado]}»: está «
            {NOMBRE_ESTADO[rechazado.estado_actual]}»
          </p>
        )}
      </td>
      <td className="px-4 py-3 text-right font-medium whitespace-nowrap text-slate-900 tabular-nums">
        {formatearMoneda(pedido.total)}
      </td>
      <td className="px-4 py-3">
        <AccionesEstado pedido={pedido} compacto />
      </td>
    </tr>
  )
}
