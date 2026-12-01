import { createContext } from 'react'

import type { ItemCatalogo } from '../../types/catalogo'
import type { LineaCarrito } from './almacenamiento'

export interface CarritoContextValue {
  /** Renglones en el orden en que se agregaron. */
  lineas: LineaCarrito[]
  /** Cantidad de productos distintos (lo que muestra el indicador del encabezado). */
  cantidadProductos: number
  /** Suma estimada de los subtotales, en pesos. El total real lo calcula el servidor (RN-08). */
  totalEstimado: number
  /** Suma un bulto del producto (o lo agrega con 1). Nunca pasa de 999. */
  agregar: (item: ItemCatalogo) => void
  /** Fija la cantidad de un renglón, acotada a 1–999. */
  cambiarCantidad: (producto: number, cantidad: number) => void
  quitar: (producto: number) => void
  vaciar: () => void
}

export const CarritoContext = createContext<CarritoContextValue | null>(null)
