import { type ReactNode, useState } from 'react'
import { Link } from 'react-router'

import { AlertaError } from '../../components/ui/AlertaError'
import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import { formatearFecha, formatearFechaHora, formatearMoneda } from '../../lib/format'
import type { Pedido, Perspectiva, ProximaEntrega } from '../../types/pedido'
import { useCrearPedido, useProximaEntrega } from '../pedidos/queries'
import { BarraMinimo } from './BarraMinimo'
import { LineaPedido } from './LineaPedido'
import { useCarrito } from './useCarrito'

/** Lo que la pantalla de confirmación recibe al navegar (además del id en la URL). */
export interface EstadoConfirmacion {
  /** Fecha de entrega que el carrito mostraba al confirmar, para avisar si cambió (RN-02). */
  fechaEsperada?: string
}

/** Textos que cambian según quién arma el pedido: el comercio o la distribuidora. */
const TEXTOS = {
  cliente: {
    llega: 'Si confirmás ahora, tu pedido llega el',
    modificable: 'Vas a poder modificarlo o cancelarlo hasta el',
    yaTiene: (_comercio: string, numero: string) => `Ya tenés el pedido ${numero} para esa fecha.`,
    bloqueoPedido: 'Ya tenés un pedido para esta entrega.',
    bloqueoMinimo: 'Todavía no llegás al pedido mínimo.',
    estimados:
      'Los precios son estimados: el total final lo calcula la distribuidora al confirmar.',
  },
  distribuidora: {
    llega: 'Si lo confirmás ahora, el pedido llega el',
    modificable: 'Se va a poder modificar o cancelar hasta el',
    yaTiene: (comercio: string, numero: string) =>
      `${comercio} ya tiene el pedido ${numero} para esa fecha.`,
    bloqueoPedido: 'El cliente ya tiene un pedido para esta entrega.',
    bloqueoMinimo: 'Todavía no llega al pedido mínimo.',
    estimados: 'Los precios son estimados: el total final se calcula al confirmar.',
  },
} satisfies Record<Perspectiva, unknown>

type Textos = (typeof TEXTOS)[Perspectiva]

/** Fecha de entrega, hasta cuándo se puede modificar (RN-02) y pedido existente (RN-04). */
function AvisoEntrega({
  entrega,
  textos,
  comercio,
  rutaPedido,
}: {
  entrega: ProximaEntrega
  textos: Textos
  comercio: string
  rutaPedido: (id: number) => string
}) {
  return (
    <div className="space-y-3">
      <div className="rounded-lg bg-sky-50 p-4 text-sm text-sky-900 ring-1 ring-sky-200">
        <p>
          {textos.llega} <strong>{formatearFecha(entrega.fecha_entrega)}</strong>.
        </p>
        <p className="mt-1">
          {textos.modificable} {formatearFechaHora(entrega.corte)}.
        </p>
      </div>
      {entrega.pedido_existente && (
        <div
          role="alert"
          className="rounded-lg bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200"
        >
          <p className="font-semibold">
            {textos.yaTiene(comercio, entrega.pedido_existente.numero)}
          </p>
          <p className="mt-1">
            Solo se puede tener un pedido por entrega. Para sumar productos, modificá ese pedido.
          </p>
          <Link
            to={rutaPedido(entrega.pedido_existente.id)}
            className="mt-2 inline-block font-medium underline"
          >
            Ver el pedido {entrega.pedido_existente.numero}
          </Link>
        </div>
      )}
    </div>
  )
}

interface Props {
  /** Comercio del pedido: lo manda ADMIN u OPERADOR (HU-11); el CLIENTE no. */
  cliente?: number
  /** Nombre del comercio, para los avisos. */
  comercio: string
  perspectiva: Perspectiva
  /** Ruta al detalle de un pedido (para el aviso de RN-04). */
  rutaPedido: (id: number) => string
  /** Con el pedido ya confirmado y el carrito vacío. */
  onConfirmado: (pedido: Pedido, estado: EstadoConfirmacion) => void
  /** Qué mostrar con el carrito vacío. */
  vacio: ReactNode
}

/**
 * Armado del pedido sobre el carrito del contexto: renglones con cantidad, total
 * estimado, pedido mínimo (RN-01), fecha de entrega (RN-02), aviso de pedido existente
 * (RN-04) y confirmación. Lo usan el carrito del CLIENTE (HU-09) y la carga de un pedido
 * a nombre de un cliente (HU-11). Pensado primero para el celular.
 *
 * Los totales son estimados con los precios del catálogo: el real lo calcula el servidor
 * al confirmar (RN-08). Los errores de un renglón (RN-06 sin stock suficiente, RN-09
 * producto no disponible) se marcan en su línea; los demás, arriba.
 */
export function ArmadoPedido({
  cliente,
  comercio,
  perspectiva,
  rutaPedido,
  onConfirmado,
  vacio,
}: Props) {
  const textos = TEXTOS[perspectiva]
  const { lineas, totalEstimado, cambiarCantidad, quitar, vaciar } = useCarrito()
  const entrega = useProximaEntrega(cliente, lineas.length > 0)
  const crear = useCrearPedido()
  const [erroresLinea, setErroresLinea] = useState<Record<number, string>>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const [invalidas, setInvalidas] = useState<ReadonlySet<number>>(new Set())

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

  const datosEntrega = entrega.data
  const debajoDelMinimo =
    datosEntrega !== undefined && totalEstimado < Number(datosEntrega.monto_minimo)
  const yaTienePedido = Boolean(datosEntrega?.pedido_existente)
  const hayInvalidas = lineas.some((l) => invalidas.has(l.producto))
  const motivoBloqueo = hayInvalidas
    ? 'Corregí las cantidades marcadas para confirmar.'
    : yaTienePedido
      ? textos.bloqueoPedido
      : debajoDelMinimo
        ? textos.bloqueoMinimo
        : null

  function confirmar() {
    setErrorGeneral(null)
    setErroresLinea({})
    crear.mutate(
      {
        ...(cliente ? { cliente } : {}),
        items: lineas.map((l) => ({ producto: l.producto, cantidad: l.cantidad })),
      },
      {
        onSuccess: (pedido) => {
          vaciar()
          onConfirmado(pedido, { fechaEsperada: datosEntrega?.fecha_entrega })
        },
        onError: (error) => {
          const t = traducirError(error)
          if (t.item !== undefined && lineas.some((l) => l.producto === t.item)) {
            setErroresLinea({ [t.item]: t.mensaje })
          } else {
            setErrorGeneral(t.mensaje)
          }
          // La entrega pudo cambiar (pasó el corte, apareció un pedido para esa fecha).
          if (t.codigo === 'RN-02' || t.codigo === 'RN-04') void entrega.refetch()
        },
      },
    )
  }

  const errorEntrega = entrega.isError ? traducirError(entrega.error) : null

  return (
    // Con renglones, deja lugar abajo para el resumen fijo del celular.
    <div className={`space-y-4 ${lineas.length > 0 ? 'pb-40 lg:pb-0' : ''}`}>
      <AlertaError mensaje={errorGeneral} />

      {lineas.length === 0 ? (
        vacio
      ) : (
        <>
          {entrega.isPending ? (
            <p role="status" className="flex items-center gap-2 text-sm text-slate-600">
              <Spinner /> Calculando la fecha de entrega…
            </p>
          ) : errorEntrega ? (
            <div
              role="alert"
              className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
            >
              <p>
                {errorEntrega.codigo
                  ? errorEntrega.mensaje
                  : 'No pudimos calcular la fecha de entrega.'}
              </p>
              <Button variante="secundario" className="mt-3" onClick={() => entrega.refetch()}>
                Reintentar
              </Button>
            </div>
          ) : (
            datosEntrega && (
              <AvisoEntrega
                entrega={datosEntrega}
                textos={textos}
                comercio={comercio}
                rutaPedido={rutaPedido}
              />
            )
          )}

          <ul aria-label="Productos del pedido" className="space-y-3">
            {lineas.map((linea) => (
              <LineaPedido
                key={linea.producto}
                linea={linea}
                error={erroresLinea[linea.producto]}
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

          {/* En el celular el resumen queda fijo abajo; en pantallas grandes, al final. */}
          <div className="fixed inset-x-0 bottom-0 z-10 border-t border-slate-200 bg-white p-4 shadow-[0_-4px_12px_rgba(0,0,0,0.06)] lg:static lg:rounded-lg lg:border-0 lg:shadow-none lg:ring-1 lg:ring-slate-200">
            <div className="mx-auto max-w-3xl space-y-3">
              {datosEntrega && (
                <BarraMinimo
                  total={totalEstimado}
                  minimo={datosEntrega.monto_minimo}
                  zona={datosEntrega.zona}
                  perspectiva={perspectiva}
                />
              )}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p>
                  <span className="block text-xs text-slate-500">Total estimado</span>
                  <span className="text-xl font-semibold text-slate-900 tabular-nums">
                    {formatearMoneda(totalEstimado)}
                  </span>
                </p>
                <Button
                  className="flex min-w-40 items-center justify-center gap-2 py-3 text-base"
                  onClick={confirmar}
                  disabled={crear.isPending || motivoBloqueo !== null}
                  aria-describedby="carrito-motivo"
                >
                  {crear.isPending && <Spinner />}
                  {crear.isPending ? 'Confirmando…' : 'Confirmar pedido'}
                </Button>
              </div>
              <p id="carrito-motivo" className="text-xs text-slate-500">
                {motivoBloqueo ?? textos.estimados}
              </p>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
