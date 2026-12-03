import { AxiosError } from 'axios'

import type { Paginado } from '../types/api'
import type {
  Consolidado,
  EstadoPedido,
  NuevoPedido,
  Panel,
  Pedido,
  PedidoQueNoPuedeCambiar,
  PedidoResumen,
  ProximaEntrega,
} from '../types/pedido'
import { api } from './client'

/** Pedidos (/api/v1/pedidos/). */

const RUTA = '/pedidos/'

export interface FiltrosPedidos {
  estado?: EstadoPedido
  /** Fecha de entrega desde y hasta, incluidas (YYYY-MM-DD). */
  fecha_desde?: string
  fecha_hasta?: string
  /** Solo ADMIN y OPERADOR (al CLIENTE el backend se los ignora). */
  zona?: number
  cliente?: number
  /** Busca en el número y el nombre del comercio. Solo ADMIN y OPERADOR. */
  search?: string
  page?: number
  /** Por defecto 20; hasta 100. */
  page_size?: number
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
  if (filtros.fecha_desde) params.fecha_desde = filtros.fecha_desde
  if (filtros.fecha_hasta) params.fecha_hasta = filtros.fecha_hasta
  if (filtros.zona) params.zona = filtros.zona
  if (filtros.cliente) params.cliente = filtros.cliente
  if (filtros.search?.trim()) params.search = filtros.search.trim()
  if (filtros.page && filtros.page > 1) params.page = filtros.page
  if (filtros.page_size) params.page_size = filtros.page_size
  const { data } = await api.get<Paginado<PedidoResumen>>(RUTA, { params })
  return data
}

/** Fecha y zona de un reparto (panel y consolidado). */
export interface FiltrosReparto {
  /** YYYY-MM-DD. Sin fecha, el backend usa el próximo reparto y la devuelve. */
  fecha?: string
  zona?: number
}

export interface FiltrosPanel extends FiltrosReparto {
  estado?: EstadoPedido
}

/** GET /pedidos/panel/: indicadores del día (solo ADMIN y OPERADOR). */
export async function obtenerPanel(filtros: FiltrosPanel = {}): Promise<Panel> {
  const params: Record<string, string | number> = {}
  if (filtros.fecha) params.fecha = filtros.fecha
  if (filtros.zona) params.zona = filtros.zona
  if (filtros.estado) params.estado = filtros.estado
  const { data } = await api.get<Panel>(`${RUTA}panel/`, { params })
  return data
}

/** GET /pedidos/consolidado/: lo que hay que armar, por zona (solo ADMIN y OPERADOR). */
export async function obtenerConsolidado(filtros: FiltrosReparto = {}): Promise<Consolidado> {
  const params: Record<string, string | number> = {}
  if (filtros.fecha) params.fecha = filtros.fecha
  if (filtros.zona) params.zona = filtros.zona
  const { data } = await api.get<Consolidado>(`${RUTA}consolidado/`, { params })
  return data
}

/**
 * POST /pedidos/{id}/estado/: pasa el pedido a `estado` (RN-10). Solo ADMIN y OPERADOR.
 * Una transición inválida responde 409 con `estado_actual` y `permitidos`.
 */
export async function cambiarEstado(
  id: number,
  estado: EstadoPedido,
  motivo = '',
): Promise<Pedido> {
  const { data } = await api.post<Pedido>(`${RUTA}${id}/estado/`, { estado, motivo })
  return data
}

/**
 * POST /pedidos/estado-masivo/: todos o ninguno. Si alguno no puede, 409 con `pedidos`:
 * la lista de todos los que fallan (ver `pedidosQueNoPuedenCambiar`).
 */
export async function cambiarEstadoMasivo(
  ids: number[],
  estado: EstadoPedido,
): Promise<PedidoResumen[]> {
  const { data } = await api.post<PedidoResumen[]>(`${RUTA}estado-masivo/`, { ids, estado })
  return data
}

/** POST /pedidos/: confirma un pedido (del comercio del CLIENTE o a nombre de `cliente`). */
export async function crearPedido(pedido: NuevoPedido): Promise<Pedido> {
  const { data } = await api.post<Pedido>(RUTA, pedido)
  return data
}

/**
 * PUT /pedidos/{id}/items/: reemplaza los ítems (HU-12). Precios y totales los calcula el
 * servidor: los ítems sin cambios conservan su precio y los demás toman el vigente (RN-05).
 */
export async function modificarItems(
  id: number,
  items: { producto: number; cantidad: number }[],
): Promise<Pedido> {
  const { data } = await api.put<Pedido>(`${RUTA}${id}/items/`, { items })
  return data
}

/**
 * POST /pedidos/{id}/cancelar/: cancela y devuelve el stock. El motivo es opcional antes
 * del corte y obligatorio para el ADMIN después o en preparación (RN-11).
 */
export async function cancelarPedido(id: number, motivo = ''): Promise<Pedido> {
  const { data } = await api.post<Pedido>(`${RUTA}${id}/cancelar/`, { motivo })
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

/**
 * Los pedidos que no pudieron cambiar en un 409 del cambio masivo, con su estado actual.
 * Cualquier otro error devuelve una lista vacía.
 */
export function pedidosQueNoPuedenCambiar(error: unknown): PedidoQueNoPuedeCambiar[] {
  if (!(error instanceof AxiosError) || error.response?.status !== 409) return []
  const cuerpo: unknown = error.response.data
  if (typeof cuerpo !== 'object' || cuerpo === null || !('pedidos' in cuerpo)) return []
  const { pedidos } = cuerpo
  if (!Array.isArray(pedidos)) return []
  return pedidos.filter(
    (p): p is PedidoQueNoPuedeCambiar =>
      typeof p === 'object' &&
      p !== null &&
      typeof p.id === 'number' &&
      typeof p.numero === 'string' &&
      typeof p.estado_actual === 'string',
  )
}
