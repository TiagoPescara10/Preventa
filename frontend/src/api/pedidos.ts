import type { NuevoPedido, Pedido, ProximaEntrega } from '../types/pedido'
import { api } from './client'

/** Pedidos (/api/v1/pedidos/). */

const RUTA = '/pedidos/'

/** POST /pedidos/: confirma un pedido del comercio del CLIENTE. */
export async function crearPedido(pedido: NuevoPedido): Promise<Pedido> {
  const { data } = await api.post<Pedido>(RUTA, pedido)
  return data
}

/** GET /pedidos/{id}/: detalle con ítems e historial (404 si es de otro comercio). */
export async function obtenerPedido(id: number): Promise<Pedido> {
  const { data } = await api.get<Pedido>(`${RUTA}${id}/`)
  return data
}

/** GET /pedidos/proxima-entrega/: fecha, corte, mínimo y pedido existente (solo CLIENTE). */
export async function obtenerProximaEntrega(): Promise<ProximaEntrega> {
  const { data } = await api.get<ProximaEntrega>(`${RUTA}proxima-entrega/`)
  return data
}
