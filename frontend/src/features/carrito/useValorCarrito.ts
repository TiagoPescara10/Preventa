import { useCallback, useMemo } from 'react'

import type { ItemCatalogo } from '../../types/catalogo'
import { aCentavos, acotarCantidad, CANTIDAD_MAXIMA, type LineaCarrito } from './almacenamiento'
import type { CarritoContextValue } from './CarritoContext'

type Actualizar = (cambio: (lineas: LineaCarrito[]) => LineaCarrito[]) => void

/**
 * Las operaciones del carrito sobre una lista de renglones, sin importar dónde se guarda:
 * la usan el carrito persistido del CLIENTE y el carrito en memoria de la distribuidora.
 */
export function useValorCarrito(
  lineas: LineaCarrito[],
  actualizar: Actualizar,
): CarritoContextValue {
  const agregar = useCallback(
    (item: ItemCatalogo) =>
      actualizar((previas) => {
        const datos = {
          producto: item.id,
          codigo: item.codigo,
          nombre: item.nombre,
          presentacion: item.presentacion,
          precio: item.precio,
        }
        const existente = previas.find((l) => l.producto === item.id)
        if (!existente) return [...previas, { ...datos, cantidad: 1 }]
        // Ya estaba: suma uno y actualiza los datos con los del catálogo.
        return previas.map((l) =>
          l.producto === item.id
            ? { ...datos, cantidad: Math.min(CANTIDAD_MAXIMA, l.cantidad + 1) }
            : l,
        )
      }),
    [actualizar],
  )

  const cambiarCantidad = useCallback(
    (producto: number, cantidad: number) =>
      actualizar((previas) =>
        previas.map((l) =>
          l.producto === producto ? { ...l, cantidad: acotarCantidad(cantidad) } : l,
        ),
      ),
    [actualizar],
  )

  const quitar = useCallback(
    (producto: number) => actualizar((previas) => previas.filter((l) => l.producto !== producto)),
    [actualizar],
  )

  const vaciar = useCallback(() => actualizar(() => []), [actualizar])

  return useMemo<CarritoContextValue>(() => {
    const centavos = lineas.reduce((suma, l) => suma + aCentavos(l.precio) * l.cantidad, 0)
    return {
      lineas,
      cantidadProductos: lineas.length,
      totalEstimado: centavos / 100,
      agregar,
      cambiarCantidad,
      quitar,
      vaciar,
    }
  }, [lineas, agregar, cambiarCantidad, quitar, vaciar])
}
