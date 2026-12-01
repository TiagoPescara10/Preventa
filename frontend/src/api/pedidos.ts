import type { Paginado } from '../types/api'
import type {
  EstadoPedido,
  NuevoPedido,
  Pedido,
  PedidoResumen,
  ProximaEntrega,
} from '../types/pedido'
import { api } from './client'

/** Pedidos (/api/v1/pedidos/). */

const RUTA = '/pedidos/'

export interface FiltrosPedidos {
  estado?: EstadoPedido
  page?: number
}

/**
 * GET /pedidos/: del más nuevo al más viejo, paginado de a 20. El CLIENTE recibe solo
 * los de su comercio (RN-12).
 */
export async function listarPedidos(
  filtros: FiltrosPedidos = {},
): Promise<Paginado<PedidoResumen>> {
  const params: Record<string, string | number> = {}
  if (filtros.estado) params.estado = filtros.estado
  if (filtros.page && filtros.page > 1) params.page = filtros.page
  const { data } = await api.get<Paginado<PedidoResumen>>(RUTA, { params })
  return data
}

/** POST /pedidos/: confirma un pedido (del comercio del CLIENTE o a nombre de `cliente`). */
export async function crearPedido(pedido: NuevoPedido): Promise<Pedido> {
  const { data } = await api.post<Pedido>(RUTA, pedido)
  return data
}

/** GET /pedidos/{id}/: detalle con ítems e historial (404 si es de otro comercio). */
export async function obtenerPedido(id: number): Promise<Pedido> {
  const { data } = await api.get<Pedido>(`${RUTA}${id}/`)
  return data
}

/**
 * GET /pedidos/proxima-entrega/: fecha, corte, mínimo y pedido existente. El CLIENTE no
 * manda `cliente` (es su comercio); ADMIN y OPERADOR lo tienen que mandar.
 */
export async function obtenerProximaEntrega(cliente?: number): Promise<ProximaEntrega> {
  const { data } = await api.get<ProximaEntrega>(`${RUTA}proxima-entrega/`, {
    params: cliente ? { cliente } : {},
  })
  return data
}
