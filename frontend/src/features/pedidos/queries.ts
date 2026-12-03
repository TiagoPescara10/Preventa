import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  cambiarEstado,
  cambiarEstadoMasivo,
  cancelarPedido,
  crearPedido,
  type FiltrosPanel,
  type FiltrosPedidos,
  type FiltrosReparto,
  listarPedidos,
  modificarItems,
  obtenerConsolidado,
  obtenerPanel,
  obtenerPedido,
  obtenerProximaEntrega,
} from '../../api/pedidos'
import { notificar } from '../../lib/notificaciones'
import type { EstadoPedido } from '../../types/pedido'
import { CLAVE_CATALOGO } from '../catalogo/queries'
import { CLAVE_PRODUCTOS } from '../productos/queries'
import { NOMBRE_ESTADO } from './estados'

export const CLAVE_PEDIDOS = ['pedidos'] as const

/**
 * A qué entrega iría un pedido confirmado ahora (fecha, corte, mínimo y pedido existente).
 * `cliente` solo para ADMIN y OPERADOR.
 * Se vuelve a pedir cada minuto: si pasa el corte con la pantalla abierta, el aviso cambia
 * a la entrega siguiente.
 */
export function useProximaEntrega(cliente: number | undefined, habilitada = true) {
  return useQuery({
    // Sin cliente es la del comercio del CLIENTE; con cliente, la de ese comercio (HU-11).
    queryKey: [...CLAVE_PEDIDOS, 'proxima-entrega', cliente ?? 'propia'],
    queryFn: () => obtenerProximaEntrega(cliente),
    enabled: habilitada,
    refetchInterval: 60_000,
    meta: { silenciarError: true },
  })
}

/** Pedidos con "Cargar más": cada página se suma a las anteriores. */
export function usePedidos(filtros: Omit<FiltrosPedidos, 'page'>) {
  return useInfiniteQuery({
    queryKey: [...CLAVE_PEDIDOS, 'lista', filtros],
    queryFn: ({ pageParam }) => listarPedidos({ ...filtros, page: pageParam }),
    initialPageParam: 1,
    getNextPageParam: (ultima, paginas) => (ultima.next ? paginas.length + 1 : undefined),
    placeholderData: keepPreviousData,
    meta: { silenciarError: true },
  })
}

/**
 * Detalle de un pedido. El recién creado ya está en caché (lo guarda useCrearPedido).
 * Con un id inválido no pide nada (`habilitada` en false).
 */
export function usePedido(id: number, habilitada = true) {
  return useQuery({
    queryKey: [...CLAVE_PEDIDOS, 'detalle', id],
    queryFn: () => obtenerPedido(id),
    enabled: habilitada,
    // Recién creado viene de la respuesta del POST: no hace falta volver a pedirlo al montar.
    staleTime: 30_000,
    meta: { silenciarError: true },
  })
}

/**
 * Confirma el pedido. Al terminar bien invalida los pedidos (el listado y la próxima
 * entrega, que ahora tiene un pedido existente) y el catálogo (cambió el stock).
 * Los errores los muestra la pantalla del carrito: los de un renglón en su línea.
 */
export function useCrearPedido() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: crearPedido,
    meta: { silenciarError: true },
    onSuccess: (pedido) => {
      const detalle = [...CLAVE_PEDIDOS, 'detalle', pedido.id]
      queryClient.setQueryData(detalle, pedido)
      // Todo lo de pedidos menos el detalle recién guardado (vino en la respuesta).
      void queryClient.invalidateQueries({
        queryKey: CLAVE_PEDIDOS,
        predicate: (query) => JSON.stringify(query.queryKey) !== JSON.stringify(detalle),
      })
      void queryClient.invalidateQueries({ queryKey: CLAVE_CATALOGO })
    },
  })
}

/**
 * Pedidos de a una página, para las tablas de la distribuidora (panel y listado).
 * Mientras carga otra página o filtro, mantiene la anterior a la vista.
 */
export function useTablaPedidos(filtros: FiltrosPedidos, habilitada = true) {
  return useQuery({
    queryKey: [...CLAVE_PEDIDOS, 'tabla', filtros],
    queryFn: () => listarPedidos(filtros),
    enabled: habilitada,
    placeholderData: keepPreviousData,
    meta: { silenciarError: true },
  })
}

/** Indicadores del panel del día (HU-15). Sin fecha, el backend usa el próximo reparto. */
export function usePanel(filtros: FiltrosPanel) {
  return useQuery({
    queryKey: [...CLAVE_PEDIDOS, 'panel', filtros],
    queryFn: () => obtenerPanel(filtros),
    placeholderData: keepPreviousData,
    meta: { silenciarError: true },
  })
}

/**
 * Consolidado de armado (HU-16). Va bajo la clave de pedidos: cambia al modificar,
 * cancelar o pasar de estado un pedido, y se refresca con todo lo demás.
 */
export function useConsolidado(filtros: FiltrosReparto) {
  return useQuery({
    queryKey: [...CLAVE_PEDIDOS, 'consolidado', filtros],
    queryFn: () => obtenerConsolidado(filtros),
    placeholderData: keepPreviousData,
    meta: { silenciarError: true },
  })
}

/**
 * Después de cambiar un pedido (estado, ítems o cancelación) se refresca todo lo de
 * pedidos (panel, tablas, listados, próxima entrega y detalle) y el stock, que cambia al
 * modificar, cancelar o marcar NO_ENTREGADO (RN-06).
 */
function useRefrescarPedidos() {
  const queryClient = useQueryClient()
  // No devuelve la promesa a propósito: TanStack espera lo que devuelve `onSettled` antes de
  // llamar a los callbacks de `mutate`, y el diálogo quedaría en «Cancelando…» hasta que se
  // recarguen todas las pantallas.
  return () => {
    void queryClient.invalidateQueries({ queryKey: CLAVE_PEDIDOS })
    void queryClient.invalidateQueries({ queryKey: CLAVE_CATALOGO })
    void queryClient.invalidateQueries({ queryKey: CLAVE_PRODUCTOS })
  }
}

/** Pasa un pedido al estado siguiente (RN-10). Los errores los muestra quien la usa. */
export function useCambiarEstado() {
  const queryClient = useQueryClient()
  const refrescar = useRefrescarPedidos()
  return useMutation({
    mutationFn: ({ id, estado, motivo }: { id: number; estado: EstadoPedido; motivo?: string }) =>
      cambiarEstado(id, estado, motivo),
    meta: { silenciarError: true },
    // El aviso va acá y no en el `mutate` del botón: si el pedido llega a un estado final,
    // el detalle saca los botones y TanStack ya no llama a los callbacks del componente.
    onSuccess: (pedido) => {
      notificar.exito(`${pedido.numero} pasó a «${NOMBRE_ESTADO[pedido.estado]}»`)
      queryClient.setQueryData([...CLAVE_PEDIDOS, 'detalle', pedido.id], pedido)
    },
    // También si falla: un 409 suele ser porque otro ya lo cambió, y conviene verlo.
    onSettled: refrescar,
  })
}

/**
 * Pasa varios pedidos al mismo estado: todos o ninguno. Si alguno no puede, 409 con la
 * lista (ver `pedidosQueNoPuedenCambiar`); igual se refresca para ver los estados reales.
 */
export function useCambiarEstadoMasivo() {
  const refrescar = useRefrescarPedidos()
  return useMutation({
    mutationFn: ({ ids, estado }: { ids: number[]; estado: EstadoPedido }) =>
      cambiarEstadoMasivo(ids, estado),
    meta: { silenciarError: true },
    onSettled: refrescar,
  })
}

/**
 * Reemplaza los ítems de un pedido (HU-12). Los errores (los de un renglón con `item`,
 * RN-01, el 409 de RN-03 si pasó el corte) los muestra el editor.
 */
export function useModificarPedido() {
  const queryClient = useQueryClient()
  const refrescar = useRefrescarPedidos()
  return useMutation({
    mutationFn: ({ id, items }: { id: number; items: { producto: number; cantidad: number }[] }) =>
      modificarItems(id, items),
    meta: { silenciarError: true },
    onSuccess: (pedido) => {
      notificar.exito(`Se guardaron los cambios del pedido ${pedido.numero}`)
      queryClient.setQueryData([...CLAVE_PEDIDOS, 'detalle', pedido.id], pedido)
    },
    onSettled: refrescar,
  })
}

/**
 * Cancela un pedido (HU-12 y HU-14). El aviso de éxito va acá: al cancelarse, el detalle
 * saca el botón. Los errores los muestra el diálogo.
 */
export function useCancelarPedido() {
  const queryClient = useQueryClient()
  const refrescar = useRefrescarPedidos()
  return useMutation({
    mutationFn: ({ id, motivo }: { id: number; motivo?: string }) => cancelarPedido(id, motivo),
    meta: { silenciarError: true },
    onSuccess: (pedido) => {
      notificar.exito(`Se canceló el pedido ${pedido.numero}`)
      queryClient.setQueryData([...CLAVE_PEDIDOS, 'detalle', pedido.id], pedido)
    },
    // También si falla: un 409 suele ser porque pasó el corte o cambió el estado.
    onSettled: refrescar,
  })
}
