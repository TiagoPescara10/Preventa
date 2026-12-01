import { type ReactNode, useCallback, useEffect, useRef, useState } from 'react'

import { useAuth } from '../../hooks/useAuth'
import { borrarCarrito, guardarCarrito, leerCarrito, type LineaCarrito } from './almacenamiento'
import { CarritoContext } from './CarritoContext'
import { useValorCarrito } from './useValorCarrito'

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

  const valor = useValorCarrito(estado.lineas, actualizar)

  return <CarritoContext value={valor}>{children}</CarritoContext>
}
