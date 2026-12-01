import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from 'react'

import { useAuth } from '../../hooks/useAuth'
import type { ItemCatalogo } from '../../types/catalogo'
import {
  aCentavos,
  acotarCantidad,
  borrarCarrito,
  CANTIDAD_MAXIMA,
  guardarCarrito,
  leerCarrito,
  type LineaCarrito,
} from './almacenamiento'
import { CarritoContext, type CarritoContextValue } from './CarritoContext'

interface Estado {
  /** Dueño del carrito: el usuario CLIENTE de la sesión, o null. */
  usuarioId: number | null
  lineas: LineaCarrito[]
}

function cargar(usuarioId: number | null): Estado {
  return { usuarioId, lineas: usuarioId === null ? [] : leerCarrito(usuarioId) }
}

/**
 * Carrito del CLIENTE para toda la app (HU-09).
 *
 * - Se guarda en localStorage con una clave por usuario y se recupera al volver a entrar.
 * - Se vacía al cerrar sesión (no si la sesión expiró: al volver a entrar sigue ahí) y
 *   al confirmar el pedido (lo hace la pantalla del carrito).
 * - Para ADMIN y OPERADOR, o sin sesión, está siempre vacío.
 */
export function CarritoProvider({ children }: { children: ReactNode }) {
  const { usuario, motivoSinSesion } = useAuth()
  const usuarioId = usuario?.rol === 'CLIENTE' ? usuario.id : null
  const [estado, setEstado] = useState<Estado>(() => cargar(usuarioId))

  // Cambió el usuario (login, logout, otro usuario): se carga su carrito.
  if (estado.usuarioId !== usuarioId) setEstado(cargar(usuarioId))

  // Al cerrar sesión se borra el carrito del usuario que salió.
  const anterior = useRef(usuarioId)
  useEffect(() => {
    if (anterior.current !== null && usuarioId === null && motivoSinSesion === 'logout') {
      borrarCarrito(anterior.current)
    }
    anterior.current = usuarioId
  }, [usuarioId, motivoSinSesion])

  useEffect(() => {
    if (estado.usuarioId !== null) guardarCarrito(estado.usuarioId, estado.lineas)
  }, [estado])

  const actualizar = useCallback((cambio: (lineas: LineaCarrito[]) => LineaCarrito[]) => {
    setEstado((previo) =>
      previo.usuarioId === null ? previo : { ...previo, lineas: cambio(previo.lineas) },
    )
  }, [])

  const agregar = useCallback(
    (item: ItemCatalogo) =>
      actualizar((lineas) => {
        const datos = {
          producto: item.id,
          codigo: item.codigo,
          nombre: item.nombre,
          presentacion: item.presentacion,
          precio: item.precio,
        }
        const existente = lineas.find((l) => l.producto === item.id)
        if (!existente) return [...lineas, { ...datos, cantidad: 1 }]
        // Ya estaba: suma uno y actualiza los datos con los del catálogo.
        return lineas.map((l) =>
          l.producto === item.id
            ? { ...datos, cantidad: Math.min(CANTIDAD_MAXIMA, l.cantidad + 1) }
            : l,
        )
      }),
    [actualizar],
  )

  const cambiarCantidad = useCallback(
    (producto: number, cantidad: number) =>
      actualizar((lineas) =>
        lineas.map((l) =>
          l.producto === producto ? { ...l, cantidad: acotarCantidad(cantidad) } : l,
        ),
      ),
    [actualizar],
  )

  const quitar = useCallback(
    (producto: number) => actualizar((lineas) => lineas.filter((l) => l.producto !== producto)),
    [actualizar],
  )

  const vaciar = useCallback(() => actualizar(() => []), [actualizar])

  const valor = useMemo<CarritoContextValue>(() => {
    const centavos = estado.lineas.reduce((suma, l) => suma + aCentavos(l.precio) * l.cantidad, 0)
    return {
      lineas: estado.lineas,
      cantidadProductos: estado.lineas.length,
      totalEstimado: centavos / 100,
      agregar,
      cambiarCantidad,
      quitar,
      vaciar,
    }
  }, [estado.lineas, agregar, cambiarCantidad, quitar, vaciar])

  return <CarritoContext value={valor}>{children}</CarritoContext>
}
