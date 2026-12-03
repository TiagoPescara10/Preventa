import { type ReactNode, useCallback, useState } from 'react'

import type { LineaCarrito } from './almacenamiento'
import { CarritoContext } from './CarritoContext'
import { useValorCarrito } from './useValorCarrito'

/**
 * Carrito que vive solo mientras la pantalla está abierta: el que arma la distribuidora
 * a nombre de un cliente (HU-11). Reemplaza al del CLIENTE para todo lo que tiene
 * adentro (catálogo con "Agregar", renglones, confirmación), así nunca se mezclan.
 * También lo usa el editor de un pedido (HU-12), que arranca con los ítems del pedido
 * (`inicial`, que se lee solo al montar).
 */
export function CarritoEnMemoriaProvider({
  children,
  inicial = [],
}: {
  children: ReactNode
  inicial?: LineaCarrito[]
}) {
  const [lineas, setLineas] = useState<LineaCarrito[]>(inicial)
  const actualizar = useCallback(
    (cambio: (previas: LineaCarrito[]) => LineaCarrito[]) => setLineas(cambio),
    [],
  )
  const valor = useValorCarrito(lineas, actualizar)
  return <CarritoContext value={valor}>{children}</CarritoContext>
}
