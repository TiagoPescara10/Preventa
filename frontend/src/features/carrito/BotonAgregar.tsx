import type { ItemCatalogo } from '../../types/catalogo'
import { CANTIDAD_MAXIMA } from './almacenamiento'
import { useCarrito } from './useCarrito'

const TEXTOS = {
  carrito: { agregar: 'al carrito', en: 'En el carrito' },
  pedido: { agregar: 'al pedido', en: 'En el pedido' },
}

/** A dónde suma el botón: el carrito o un pedido que se está modificando (HU-12). */
export type DestinoAgregar = keyof typeof TEXTOS

/**
 * Botón "Agregar" de una tarjeta del catálogo. Suma un bulto por clic y muestra cuántos
 * hay en el carrito (o en el pedido que se modifica). Deshabilitado sin stock o con el
 * máximo (999).
 */
export function BotonAgregar({
  item,
  destino = 'carrito',
}: {
  item: ItemCatalogo
  destino?: DestinoAgregar
}) {
  const textos = TEXTOS[destino]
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
        aria-label={`Agregar ${item.nombre} ${textos.agregar}`}
        aria-describedby={enCarrito > 0 ? idEstado : undefined}
        className="min-h-11 flex-1 rounded-md bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:ring-offset-2 focus-visible:outline-none disabled:bg-slate-300 disabled:text-slate-600 sm:min-h-0"
      >
        Agregar
      </button>
      <p id={idEstado} aria-live="polite" className="shrink-0 text-sm font-medium text-emerald-800">
        {enCarrito > 0 && `${textos.en}: ${enCarrito}`}
      </p>
    </div>
  )
}
