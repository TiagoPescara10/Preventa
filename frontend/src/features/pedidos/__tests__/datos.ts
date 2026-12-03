import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'

import type { Pedido, PedidoResumen } from '../../../types/pedido'

/** Datos de prueba compartidos por los tests de pedidos. */

export const PEDIDO: Pedido = {
  id: 77,
  numero: 'A-1001',
  cliente: 5,
  comercio: 'Almacén Doña Rosa',
  zona: 'Zona Norte',
  monto_minimo: '50000.00',
  fecha_entrega: '2026-12-08',
  corte: '2026-12-07T18:00:00-03:00',
  puede_modificar: true,
  puede_cancelar: true,
  estado: 'CONFIRMADO',
  total: '97000.00',
  observaciones: '',
  items: [
    {
      producto: 10,
      codigo: 'YER-1',
      nombre: 'Yerba 1kg',
      presentacion: 'Bulto x10',
      cantidad: 2,
      precio_unitario: '38500.00',
      subtotal: '77000.00',
    },
    {
      producto: 20,
      codigo: 'ACE-1',
      nombre: 'Aceite 900ml',
      presentacion: 'Caja x12',
      cantidad: 1,
      precio_unitario: '20000.00',
      subtotal: '20000.00',
    },
  ],
  historial: [
    {
      estado_anterior: null,
      estado_nuevo: 'CONFIRMADO',
      usuario: 'Rosa',
      fecha: '2026-12-01T10:15:00-03:00',
      motivo: '',
    },
  ],
  modificaciones: [],
}

export function resumen(id: number, extra: Partial<PedidoResumen> = {}): PedidoResumen {
  return {
    id,
    numero: `A-${1000 + id}`,
    cliente: 5,
    comercio: 'Almacén Doña Rosa',
    zona: 'Norte',
    fecha_entrega: '2026-12-08',
    estado: 'CONFIRMADO',
    total: '97000.00',
    cantidad_items: 2,
    ...extra,
  }
}

const config = { headers: new AxiosHeaders() } as InternalAxiosRequestConfig

export function errorHttp(status: number, data?: unknown) {
  return new AxiosError(`HTTP ${status}`, AxiosError.ERR_BAD_REQUEST, config, null, {
    status,
    data,
    statusText: String(status),
    headers: new AxiosHeaders(),
    config,
  })
}
