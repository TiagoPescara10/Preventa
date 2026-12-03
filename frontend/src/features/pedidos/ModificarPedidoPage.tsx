import { useEffect, useRef, useState } from 'react'
import { Link, useBlocker, useNavigate, useParams } from 'react-router'

import { AlertaError } from '../../components/ui/AlertaError'
import { Button } from '../../components/ui/Button'
import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { Spinner } from '../../components/ui/Spinner'
import { useAuth } from '../../hooks/useAuth'
import { traducirError } from '../../lib/errores'
import { formatearFecha, formatearFechaHora, formatearMoneda } from '../../lib/format'
import type { Pedido, Perspectiva } from '../../types/pedido'
import { BarraMinimo } from '../carrito/BarraMinimo'
import { CarritoEnMemoriaProvider } from '../carrito/CarritoEnMemoriaProvider'
import { LineaPedido } from '../carrito/LineaPedido'
import { useCarrito } from '../carrito/useCarrito'
import { ProductosDelCatalogo } from '../catalogo/CatalogoPage'
import { useCliente } from '../clientes/queries'
import {
  avisoDeBloqueo,
  cambiosEntre,
  describirCambio,
  type EstadoDetalle,
  lineasDe,
} from './modificacion'
import { useModificarPedido, usePedido } from './queries'

const enlaceSecundario =
  'inline-flex min-h-11 sm:min-h-0 items-center justify-center rounded-md bg-white px-4 py-2 text-sm ' +
  'font-medium ' +
  'text-slate-900 ring-1 ring-slate-300 hover:bg-slate-50 focus-visible:ring-2 ' +
  'focus-visible:ring-slate-900 focus-visible:outline-none'

const TEXTOS = {
  cliente: {
    hasta: 'Podés modificarlo hasta el',
    vacio:
      'Quitaste todos los productos. Un pedido necesita al menos uno: si ya no lo querés, cancelalo desde el detalle.',
    sinCambios: 'Todavía no hiciste cambios.',
    minimo: 'Todavía no llegás al pedido mínimo.',
  },
  distribuidora: {
    hasta: 'Se puede modificar hasta el',
    vacio:
      'Se quitaron todos los productos. Un pedido necesita al menos uno: para anularlo, cancelalo desde el detalle.',
    sinCambios: 'Todavía no hay cambios.',
    minimo: 'Todavía no llega al pedido mínimo.',
  },
} satisfies Record<Perspectiva, unknown>

/** Catálogo para sumar productos: el del CLIENTE o el de la lista del comercio del pedido. */
function CatalogoParaAgregar({
  pedido,
  perspectiva,
}: {
  pedido: Pedido
  perspectiva: Perspectiva
}) {
  const { usuario } = useAuth()
  const esCliente = perspectiva === 'cliente'
  const cliente = useCliente(esCliente ? null : pedido.cliente)
  if (esCliente) {
    return <ProductosDelCatalogo lista={undefined} esCliente esAdmin={false} destino="pedido" />
  }
  if (cliente.isPending) {
    return (
      <p role="status" className="flex items-center gap-2 text-slate-600">
        <Spinner /> Cargando el catálogo del comercio…
      </p>
    )
  }
  if (cliente.isError) {
    return <AlertaError mensaje={traducirError(cliente.error).mensaje} />
  }
  const lista = cliente.data.lista_precios
  return (
    <ProductosDelCatalogo
      lista={{ id: lista.id, nombre: lista.nombre, activo: true }}
      esCliente={false}
      esAdmin={usuario?.rol === 'ADMIN'}
      conCarrito
      destino="pedido"
    />
  )
}

interface PropsEditor {
  pedido: Pedido
  perspectiva: Perspectiva
  rutaDetalle: string
}

function Editor({ pedido, perspectiva, rutaDetalle }: PropsEditor) {
  const textos = TEXTOS[perspectiva]
  const navigate = useNavigate()
  const { lineas, totalEstimado, cambiarCantidad, quitar } = useCarrito()
  const modificar = useModificarPedido()
  const [erroresLinea, setErroresLinea] = useState<Record<number, string>>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [invalidas, setInvalidas] = useState<ReadonlySet<number>>(new Set())
  const [mostrarCatalogo, setMostrarCatalogo] = useState(false)
  const arriba = useRef<HTMLDivElement>(null)
  // Al guardar (o al volver al detalle por el corte) no hay que preguntar antes de salir.
  const saliendo = useRef(false)

  const originales = new Map(pedido.items.map((i) => [i.producto, i]))
  const cambios = cambiosEntre(pedido.items, lineas)
  const hayCambios = cambios.length > 0

  const salida = useBlocker(
    ({ currentLocation, nextLocation }) =>
      hayCambios && !saliendo.current && currentLocation.pathname !== nextLocation.pathname,
  )
  useEffect(() => {
    if (!hayCambios) return
    const avisar = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener('beforeunload', avisar)
    return () => window.removeEventListener('beforeunload', avisar)
  }, [hayCambios])

  function limpiarErrorDe(producto: number) {
    setErroresLinea((previos) => {
      if (!(producto in previos)) return previos
      const resto = { ...previos }
      delete resto[producto]
      return resto
    })
  }

  function marcarValidez(producto: number, valida: boolean) {
    setInvalidas((previas) => {
      if (valida === !previas.has(producto)) return previas
      const nuevas = new Set(previas)
      if (valida) nuevas.delete(producto)
      else nuevas.add(producto)
      return nuevas
    })
  }

  const debajoDelMinimo = totalEstimado < Number(pedido.monto_minimo)
  const hayInvalidas = lineas.some((l) => invalidas.has(l.producto))
  const motivoBloqueo =
    lineas.length === 0
      ? textos.vacio
      : hayInvalidas
        ? 'Corregí las cantidades marcadas para guardar.'
        : !hayCambios
          ? textos.sinCambios
          : debajoDelMinimo
            ? textos.minimo
            : null

  function guardar() {
    setErrorGeneral(null)
    setErroresLinea({})
    const cambiosEnviados = cambios
    modificar.mutate(
      {
        id: pedido.id,
        items: lineas.map((l) => ({ producto: l.producto, cantidad: l.cantidad })),
      },
      {
        onSuccess: () => {
          saliendo.current = true
          void navigate(rutaDetalle, { replace: true })
        },
        onError: (error) => {
          const t = traducirError(error)
          // Pasó el corte (o cambió el estado) mientras editaba: vuelve al detalle con el
          // motivo y lo que quiso cambiar, para que no lo pierda de vista.
          if (t.status === 409) {
            saliendo.current = true
            const estado: EstadoDetalle = {
              noGuardado: { mensaje: t.mensaje, cambios: cambiosEnviados },
            }
            void navigate(rutaDetalle, { replace: true, state: estado })
          } else if (t.item !== undefined && lineas.some((l) => l.producto === t.item)) {
            setErroresLinea({ [t.item]: t.mensaje })
          } else {
            setErrorGeneral(t.mensaje)
            arriba.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
          }
        },
      },
    )
  }

  function nota(producto: number, cantidad: number) {
    const original = originales.get(producto)
    if (!original) return 'Producto nuevo: toma el precio vigente de la lista.'
    if (original.cantidad !== cantidad) {
      return 'Cambió la cantidad: al guardar toma el precio vigente de la lista.'
    }
    return undefined
  }

  return (
    <div ref={arriba} className="scroll-mt-4 space-y-4 pb-48 lg:pb-0">
      <AlertaError mensaje={errorGeneral} />

      <div className="space-y-2 rounded-lg bg-sky-50 p-4 text-sm text-sky-900 ring-1 ring-sky-200">
        <p>
          {textos.hasta} <strong>{formatearFechaHora(pedido.corte)}</strong>. Entrega:{' '}
          {formatearFecha(pedido.fecha_entrega)}.
        </p>
        <p>
          Los productos que no cambies conservan su precio. Los que agregues o a los que les cambies
          la cantidad toman el precio vigente de la lista, que puede ser distinto: el total final se
          calcula al guardar.
        </p>
      </div>

      <section aria-labelledby="editor-productos" className="space-y-3">
        <h2 id="editor-productos" className="text-lg font-semibold text-slate-900">
          Productos
        </h2>
        {lineas.length === 0 ? (
          <p className="rounded-lg bg-white p-4 text-slate-700 ring-1 ring-slate-200">
            {textos.vacio}
          </p>
        ) : (
          <ul aria-label="Productos del pedido" className="space-y-3">
            {lineas.map((linea) => (
              <LineaPedido
                key={linea.producto}
                linea={linea}
                error={erroresLinea[linea.producto]}
                nota={nota(linea.producto, linea.cantidad)}
                onCantidad={(cantidad) => {
                  limpiarErrorDe(linea.producto)
                  cambiarCantidad(linea.producto, cantidad)
                }}
                onQuitar={() => {
                  limpiarErrorDe(linea.producto)
                  marcarValidez(linea.producto, true)
                  quitar(linea.producto)
                }}
                onValidez={(valida) => marcarValidez(linea.producto, valida)}
              />
            ))}
          </ul>
        )}
      </section>

      <section aria-labelledby="editor-agregar" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="editor-agregar" className="text-lg font-semibold text-slate-900">
            Agregar productos
          </h2>
          <Button
            variante="secundario"
            aria-expanded={mostrarCatalogo}
            aria-controls="editor-catalogo"
            onClick={() => setMostrarCatalogo((v) => !v)}
          >
            {mostrarCatalogo ? 'Ocultar el catálogo' : 'Ver el catálogo'}
          </Button>
        </div>
        <div id="editor-catalogo" hidden={!mostrarCatalogo}>
          {mostrarCatalogo && <CatalogoParaAgregar pedido={pedido} perspectiva={perspectiva} />}
        </div>
      </section>

      {/* En el celular el resumen queda fijo abajo; en pantallas grandes, pegado al pie. */}
      <div className="fixed inset-x-0 bottom-0 z-10 border-t border-slate-200 bg-white p-4 shadow-[0_-4px_12px_rgba(0,0,0,0.06)] lg:sticky lg:bottom-4 lg:rounded-lg lg:border-0 lg:ring-1 lg:ring-slate-200">
        <div className="mx-auto max-w-3xl space-y-3">
          <BarraMinimo
            total={totalEstimado}
            minimo={pedido.monto_minimo}
            zona={pedido.zona}
            perspectiva={perspectiva}
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p>
              <span className="block text-xs text-slate-500">
                Total estimado · antes {formatearMoneda(pedido.total)}
              </span>
              <span className="text-xl font-semibold text-slate-900 tabular-nums">
                {formatearMoneda(totalEstimado)}
              </span>
            </p>
            <div className="flex gap-2">
              <Link to={rutaDetalle} className={enlaceSecundario}>
                Descartar
              </Link>
              <Button
                className="flex min-w-36 items-center justify-center gap-2"
                onClick={guardar}
                disabled={modificar.isPending || motivoBloqueo !== null}
                aria-describedby="editor-motivo"
              >
                {modificar.isPending && <Spinner />}
                {modificar.isPending ? 'Guardando…' : 'Guardar cambios'}
              </Button>
            </div>
          </div>
          <p id="editor-motivo" className="text-xs text-slate-500">
            {motivoBloqueo ??
              `${cambios.length} ${cambios.length === 1 ? 'cambio' : 'cambios'}: ${cambios.map(describirCambio).join(' · ')}`}
          </p>
        </div>
      </div>

      {salida.state === 'blocked' && (
        <DialogoConfirmacion
          titulo="¿Salir sin guardar los cambios?"
          textoConfirmar="Salir y descartar"
          variante="peligro"
          pendiente={false}
          error={null}
          onConfirmar={() => salida.proceed()}
          onCerrar={() => salida.reset()}
        >
          El pedido {pedido.numero} tiene {cambios.length}{' '}
          {cambios.length === 1 ? 'cambio' : 'cambios'} sin guardar. Si salís, se pierden.
        </DialogoConfirmacion>
      )}
    </div>
  )
}

/**
 * Modificar un pedido (HU-12): el CLIENTE en /mis-pedidos/:id/modificar y ADMIN u OPERADOR
 * en /pedidos/:id/modificar. Arranca con los ítems actuales; se cambian cantidades, se
 * quitan y se suman productos del catálogo con la lista del comercio. Muestra el pedido
 * mínimo de la zona del pedido (RN-01) y hasta cuándo se puede modificar (RN-03).
 *
 * Guarda con PUT /items/: los errores de un renglón (RN-06, RN-09, RN-05) en su línea y
 * los demás (RN-01) arriba. Si el corte pasa mientras edita (409), vuelve al detalle con
 * el motivo y los cambios que no se guardaron.
 */
export function ModificarPedidoPage({ perspectiva = 'cliente' }: { perspectiva?: Perspectiva }) {
  const { id } = useParams()
  const idValido = /^\d+$/.test(id ?? '') && Number(id) > 0
  const consulta = usePedido(Number(id), idValido)
  const rutaDetalle = `${perspectiva === 'cliente' ? '/mis-pedidos' : '/pedidos'}/${id}`
  // El pedido con el que se abrió el editor: al guardar se refresca el detalle, pero lo que
  // se está editando (y con qué se compara) no cambia por debajo.
  const [pedido, setPedido] = useState<Pedido | null>(null)
  if (pedido === null && consulta.data) setPedido(consulta.data)

  let contenido
  if (!idValido || (consulta.isError && !pedido)) {
    const error = idValido ? traducirError(consulta.error) : null
    contenido = (
      <div role="alert" className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
        <p className="text-slate-700">
          {!error || error.status === 404 ? 'No encontramos ese pedido.' : error.mensaje}
        </p>
        {error && error.status !== 404 && (
          <Button variante="secundario" className="mt-3" onClick={() => consulta.refetch()}>
            Reintentar
          </Button>
        )}
      </div>
    )
  } else if (!pedido) {
    contenido = (
      <p role="status" className="flex items-center gap-2 text-slate-600">
        <Spinner /> Cargando el pedido…
      </p>
    )
  } else if (!pedido.puede_modificar) {
    contenido = (
      <div className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200">
        <p>
          {avisoDeBloqueo(pedido, perspectiva) ??
            `El pedido ${pedido.numero} ya no se puede modificar.`}
        </p>
      </div>
    )
  } else {
    contenido = (
      <CarritoEnMemoriaProvider inicial={lineasDe(pedido.items)}>
        <Editor pedido={pedido} perspectiva={perspectiva} rutaDetalle={rutaDetalle} />
      </CarritoEnMemoriaProvider>
    )
  }

  return (
    <section className="mx-auto max-w-5xl space-y-4 p-4 sm:p-6">
      <Link
        to={rutaDetalle}
        className="-my-3 inline-flex items-center gap-1 py-3 text-sm font-medium text-slate-700 hover:text-slate-900 hover:underline"
      >
        <span aria-hidden="true">←</span> Volver al pedido
      </Link>
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">
          Modificar pedido{pedido ? ` ${pedido.numero}` : ''}
        </h1>
        {pedido && perspectiva === 'distribuidora' && (
          <p className="text-slate-600">{pedido.comercio}</p>
        )}
      </div>
      {contenido}
    </section>
  )
}
