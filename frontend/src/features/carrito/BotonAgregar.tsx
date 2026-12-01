import type { ItemCatalogo } from '../../types/catalogo'
import { CANTIDAD_MAXIMA } from './almacenamiento'
import { useCarrito } from './useCarrito'

/**
 * Botón "Agregar" de una tarjeta del catálogo (solo CLIENTE). Suma un bulto por clic y
 * muestra cuántos hay en el carrito. Deshabilitado sin stock o con el máximo (999).
 */
export function BotonAgregar({ item }: { item: ItemCatalogo }) {
  const { lineas, agregar } = useCarrito()
  const enCarrito = lineas.find((l) => l.producto === item.id)?.cantidad ?? 0
  const alMaximo = enCarrito >= CANTIDAD_MAXIMA
  const idEstado = `en-carrito-${item.id}`

  return (
    <div className="flex items-center justify-between gap-3">
      <button
        type="button"
        onClick={() => agregar(item)}
        disabled={!item.hay_stock || alMaximo}
        aria-label={`Agregar ${item.nombre} al carrito`}
        aria-describedby={enCarrito > 0 ? idEstado : undefined}
        className="flex-1 rounded-md bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:ring-offset-2 focus-visible:outline-none disabled:bg-slate-300 disabled:text-slate-600"
      >
        Agregar
      </button>
      <p id={idEstado} aria-live="polite" className="shrink-0 text-sm font-medium text-emerald-800">
        {enCarrito > 0 && `En el carrito: ${enCarrito}`}
      </p>
    </div>
  )
}
