import type { ReactNode } from 'react'

import { formatearMoneda } from '../../lib/format'
import type { ItemCatalogo } from '../../types/catalogo'

function Disponibilidad({ item }: { item: ItemCatalogo }) {
  const cantidad =
    item.stock_disponible !== undefined && item.hay_stock
      ? ` · ${item.stock_disponible.toLocaleString('es-AR')} ${item.stock_disponible === 1 ? 'bulto' : 'bultos'}`
      : ''
  return item.hay_stock ? (
    <span className="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium whitespace-nowrap text-emerald-800 ring-1 ring-emerald-200">
      Disponible{cantidad}
    </span>
  ) : (
    <span className="inline-flex items-center rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium whitespace-nowrap text-amber-800 ring-1 ring-amber-200">
      Sin stock
    </span>
  )
}

/**
 * Tarjeta de un producto del catálogo: nombre, presentación, categoría, precio y
 * disponibilidad (con la cantidad para ADMIN y OPERADOR). `acciones` queda abajo para
 * sumar el botón "Agregar" del carrito (Sprint 4).
 */
export function TarjetaProducto({ item, acciones }: { item: ItemCatalogo; acciones?: ReactNode }) {
  const idTitulo = `producto-${item.id}`
  return (
    <article
      aria-labelledby={idTitulo}
      className={`flex h-full flex-col rounded-lg bg-white p-4 ring-1 ring-slate-200 ${
        item.hay_stock ? '' : 'opacity-80'
      }`}
    >
      <p className="text-xs font-medium tracking-wide text-slate-500 uppercase">
        {item.categoria.nombre}
      </p>
      <h2 id={idTitulo} className="mt-1 text-base leading-snug font-semibold text-slate-900">
        {item.nombre}
      </h2>
      <p className="text-sm text-slate-600">
        {item.presentacion} · <span className="text-slate-500">{item.codigo}</span>
      </p>
      <div className="mt-auto flex flex-wrap items-end justify-between gap-2 pt-3">
        <p className="text-xl font-semibold text-slate-900 tabular-nums">
          {formatearMoneda(item.precio)}
        </p>
        <Disponibilidad item={item} />
      </div>
      {acciones && <div className="mt-3">{acciones}</div>}
    </article>
  )
}
