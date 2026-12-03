import { type ReactNode, useId, useState } from 'react'

import { estiloControl } from '../../components/ui/estilos'
import { formatearMoneda } from '../../lib/format'
import { aCentavos, CANTIDAD_MAXIMA, CANTIDAD_MINIMA, type LineaCarrito } from './almacenamiento'

export const MENSAJE_CANTIDAD = `Ingresá un número entero de ${CANTIDAD_MINIMA} a ${CANTIDAD_MAXIMA}.`

function leerCantidad(texto: string): number | null {
  if (!/^\d+$/.test(texto.trim())) return null
  const n = Number(texto)
  return n >= CANTIDAD_MINIMA && n <= CANTIDAD_MAXIMA ? n : null
}

const botonCantidad =
  // 44 px en el celular (sin achicarse si falta lugar); 40 px desde sm, como antes.
  'flex size-11 shrink-0 items-center justify-center rounded-md bg-white text-lg font-semibold ' +
  'sm:size-10 ' +
  'text-slate-900 ring-1 ring-slate-300 hover:bg-slate-50 focus-visible:ring-2 ' +
  'focus-visible:ring-slate-900 focus-visible:outline-none disabled:opacity-40'

interface Props {
  linea: LineaCarrito
  error?: string
  /** Aclaración debajo del precio (por ejemplo, que toma el precio vigente al guardar). */
  nota?: ReactNode
  onCantidad: (cantidad: number) => void
  onQuitar: () => void
  onValidez: (valida: boolean) => void
}

/**
 * Un renglón editable de un pedido: cantidad con − / + o escribiéndola, quitar y subtotal
 * estimado. Lo usan el carrito, la carga a nombre de un cliente y el editor de un pedido.
 */
export function LineaPedido({ linea, error, nota, onCantidad, onQuitar, onValidez }: Props) {
  // Texto que se está escribiendo; null cuando coincide con la cantidad guardada.
  const [borrador, setBorrador] = useState<string | null>(null)
  const id = useId()
  const idError = `${id}-error`
  const idCantidad = `${id}-cantidad`
  const invalida = borrador !== null
  const subtotal = (aCentavos(linea.precio) * linea.cantidad) / 100

  function escribir(texto: string) {
    const cantidad = leerCantidad(texto)
    if (cantidad === null) {
      setBorrador(texto)
      onValidez(false)
    } else {
      setBorrador(null)
      onValidez(true)
      onCantidad(cantidad)
    }
  }

  function sumar(delta: number) {
    setBorrador(null)
    onValidez(true)
    onCantidad(linea.cantidad + delta)
  }

  const mensajes = [invalida ? MENSAJE_CANTIDAD : null, error ?? null].filter(Boolean)

  return (
    <li
      aria-labelledby={`${id}-nombre`}
      className={`rounded-lg bg-white p-4 ring-1 ${error ? 'ring-2 ring-red-300' : 'ring-slate-200'}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p id={`${id}-nombre`} className="font-semibold text-slate-900">
            {linea.nombre}
          </p>
          <p className="text-sm text-slate-600">
            {linea.presentacion} · <span className="text-slate-500">{linea.codigo}</span>
          </p>
          <p className="text-sm text-slate-600">{formatearMoneda(linea.precio)} c/u</p>
          {nota && <p className="mt-1 text-xs font-medium text-amber-800">{nota}</p>}
        </div>
        <button
          type="button"
          onClick={onQuitar}
          aria-label={`Quitar ${linea.nombre} del pedido`}
          className="min-h-11 shrink-0 rounded-md px-2 py-1 text-sm font-medium text-red-700 hover:bg-red-50 focus-visible:ring-2 focus-visible:ring-red-700 focus-visible:outline-none sm:min-h-0"
        >
          Quitar
        </button>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <button
            type="button"
            className={botonCantidad}
            onClick={() => sumar(-1)}
            disabled={!invalida && linea.cantidad <= CANTIDAD_MINIMA}
            aria-label={`Restar un bulto de ${linea.nombre}`}
          >
            −
          </button>
          <label htmlFor={idCantidad} className="sr-only">
            Cantidad de {linea.nombre}
          </label>
          <input
            id={idCantidad}
            type="text"
            inputMode="numeric"
            autoComplete="off"
            className={`${estiloControl} w-20 text-center tabular-nums`}
            value={borrador ?? String(linea.cantidad)}
            onChange={(e) => escribir(e.target.value)}
            aria-invalid={invalida || Boolean(error)}
            aria-describedby={mensajes.length ? idError : undefined}
          />
          <button
            type="button"
            className={botonCantidad}
            onClick={() => sumar(1)}
            disabled={!invalida && linea.cantidad >= CANTIDAD_MAXIMA}
            aria-label={`Sumar un bulto de ${linea.nombre}`}
          >
            +
          </button>
        </div>
        <p className="text-right">
          <span className="block text-xs text-slate-500">Subtotal estimado</span>
          <span className="font-semibold text-slate-900 tabular-nums">
            {formatearMoneda(subtotal)}
          </span>
        </p>
      </div>

      {mensajes.length > 0 && (
        <div id={idError} role="alert" className="mt-2 space-y-1 text-sm text-red-700">
          {mensajes.map((m) => (
            <p key={m}>{m}</p>
          ))}
        </div>
      )}
    </li>
  )
}
