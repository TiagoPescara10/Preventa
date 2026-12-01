import {
  keepPreviousData,
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import {
  crearPedido,
  type FiltrosPedidos,
  listarPedidos,
  obtenerPedido,
  obtenerProximaEntrega,
} from '../../api/pedidos'
import { CLAVE_CATALOGO } from '../catalogo/queries'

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
