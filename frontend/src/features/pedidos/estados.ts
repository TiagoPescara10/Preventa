import type { EstadoPedido } from '../../types/pedido'

/** Estados en el orden del recorrido del pedido (para filtros y leyendas). */
export const ESTADOS_PEDIDO: readonly EstadoPedido[] = [
  'CONFIRMADO',
  'EN_PREPARACION',
  'DESPACHADO',
  'ENTREGADO',
  'NO_ENTREGADO',
  'CANCELADO',
]

export const NOMBRE_ESTADO: Record<EstadoPedido, string> = {
  CONFIRMADO: 'Confirmado',
  EN_PREPARACION: 'En preparación',
  DESPACHADO: 'Despachado',
  ENTREGADO: 'Entregado',
  NO_ENTREGADO: 'No entregado',
  CANCELADO: 'Cancelado',
}

/**
 * Color de cada estado: azul recién confirmado, ámbar en curso, violeta en camino,
 * verde entregado, rojo no entregado y gris cancelado. El texto siempre acompaña al
 * color (no depende solo de él).
 */
export const COLOR_ESTADO: Record<EstadoPedido, { fondo: string; punto: string }> = {
  CONFIRMADO: { fondo: 'bg-sky-50 text-sky-800 ring-sky-200', punto: 'bg-sky-600' },
  EN_PREPARACION: { fondo: 'bg-amber-50 text-amber-900 ring-amber-200', punto: 'bg-amber-500' },
  DESPACHADO: { fondo: 'bg-violet-50 text-violet-800 ring-violet-200', punto: 'bg-violet-600' },
  ENTREGADO: { fondo: 'bg-emerald-50 text-emerald-800 ring-emerald-200', punto: 'bg-emerald-600' },
  NO_ENTREGADO: { fondo: 'bg-red-50 text-red-800 ring-red-200', punto: 'bg-red-600' },
  CANCELADO: { fondo: 'bg-slate-100 text-slate-700 ring-slate-300', punto: 'bg-slate-500' },
}

/** Valida un estado que viene de la URL. */
export function esEstadoPedido(valor: string | null): valor is EstadoPedido {
  return valor !== null && (ESTADOS_PEDIDO as readonly string[]).includes(valor)
}

/**
 * Los pasos que se pueden dar desde cada estado con «cambiar estado» (RN-10), con el texto
 * del botón. Cancelar no está acá: va por «Cancelar pedido», que pide el motivo (RN-11).
 */
export const SIGUIENTES_PASOS: Record<EstadoPedido, readonly Paso[]> = {
  CONFIRMADO: [{ estado: 'EN_PREPARACION', texto: 'Pasar a preparación' }],
  EN_PREPARACION: [{ estado: 'DESPACHADO', texto: 'Despachar' }],
  DESPACHADO: [
    { estado: 'ENTREGADO', texto: 'Marcar entregado' },
    { estado: 'NO_ENTREGADO', texto: 'No entregado', confirmar: true },
  ],
  ENTREGADO: [],
  NO_ENTREGADO: [],
  CANCELADO: [],
}

export interface Paso {
  estado: EstadoPedido
  texto: string
  /** Pide confirmación antes de aplicarse (No entregado: devuelve el stock y es final). */
  confirmar?: boolean
}

/** Los destinos posibles de un cambio de estado, en orden (para las acciones en lote). */
export const PASOS: readonly Paso[] = Object.values(SIGUIENTES_PASOS).flat()

/** true si el pedido tiene algún paso siguiente (para no dejar un lugar vacío). */
export function tieneSiguientePaso(estado: EstadoPedido): boolean {
  return SIGUIENTES_PASOS[estado].length > 0
}
