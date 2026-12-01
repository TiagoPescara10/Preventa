import { use } from 'react'

import { CarritoContext, type CarritoContextValue } from './CarritoContext'

/** El carrito del CLIENTE. Requiere <CarritoProvider>. */
export function useCarrito(): CarritoContextValue {
  const contexto = use(CarritoContext)
  if (!contexto) {
    throw new Error('useCarrito se tiene que usar dentro de <CarritoProvider>.')
  }
  return contexto
}
