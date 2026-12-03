import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api } from '../client'
import { errorHttp } from '../../features/pedidos/__tests__/datos'
import {
  cambiarEstado,
  cambiarEstadoMasivo,
  cancelarPedido,
  crearPedido,
  listarPedidos,
  modificarItems,
  obtenerPanel,
  obtenerPedido,
  obtenerProximaEntrega,
  pedidosQueNoPuedenCambiar,
} from '../pedidos'

const adapterOriginal = api.defaults.adapter

/** Capa HTTP falsa que responde 200 con `data` y registra cada request. */
function simularServidor(data: unknown = {}) {
  const adapter = vi.fn<AxiosAdapter>(async (config) => ({
    status: 200,
    statusText: 'OK',
    data,
    headers: new AxiosHeaders(),
    config,
  }))
  api.defaults.adapter = adapter
  return adapter
}

afterEach(() => {
  api.defaults.adapter = adapterOriginal
})

describe('api de pedidos', () => {
  it('crearPedido manda solo productos y cantidades', async () => {
    const adapter = simularServidor({ id: 1, numero: 'A-1001' })

    const pedido = await crearPedido({ items: [{ producto: 3, cantidad: 2 }] })

    const config = adapter.mock.calls[0]![0]
    expect(config.method).toBe('post')
    expect(config.url).toBe('/pedidos/')
    expect(JSON.parse(config.data as string)).toEqual({ items: [{ producto: 3, cantidad: 2 }] })
    expect(pedido.numero).toBe('A-1001')
  })

  it('listarPedidos sin filtros no manda parámetros', async () => {
    const adapter = simularServidor({ count: 0, next: null, previous: null, results: [] })

    await listarPedidos()

    expect(adapter.mock.calls[0]![0].url).toBe('/pedidos/')
    expect(adapter.mock.calls[0]![0].params).toEqual({})
  })

  it('listarPedidos manda el estado y la página (desde la 2)', async () => {
    const adapter = simularServidor({ count: 0, next: null, previous: null, results: [] })

    await listarPedidos({ estado: 'ENTREGADO', page: 2 })
    await listarPedidos({ page: 1 })

    expect(adapter.mock.calls[0]![0].params).toEqual({ estado: 'ENTREGADO', page: 2 })
    expect(adapter.mock.calls[1]![0].params).toEqual({})
  })

  it('modificarItems reemplaza los ítems con PUT /items/ (sin precios)', async () => {
    const adapter = simularServidor({ id: 7 })

    await modificarItems(7, [{ producto: 3, cantidad: 5 }])

    const config = adapter.mock.calls[0]![0]
    expect(config.method).toBe('put')
    expect(config.url).toBe('/pedidos/7/items/')
    expect(JSON.parse(config.data as string)).toEqual({ items: [{ producto: 3, cantidad: 5 }] })
  })

  it('cancelarPedido manda el motivo (vacío si no hay)', async () => {
    const adapter = simularServidor({ id: 7 })

    await cancelarPedido(7, 'Cerró el local')
    await cancelarPedido(7)

    const [conMotivo, sinMotivo] = adapter.mock.calls.map(([config]) => config)
    expect(conMotivo!.method).toBe('post')
    expect(conMotivo!.url).toBe('/pedidos/7/cancelar/')
    expect(JSON.parse(conMotivo!.data as string)).toEqual({ motivo: 'Cerró el local' })
    expect(JSON.parse(sinMotivo!.data as string)).toEqual({ motivo: '' })
  })

  it('obtenerPedido pide el detalle por id', async () => {
    const adapter = simularServidor({ id: 7 })

    await obtenerPedido(7)

    expect(adapter.mock.calls[0]![0].url).toBe('/pedidos/7/')
  })

  it('obtenerProximaEntrega manda el cliente si se elige (ADMIN y OPERADOR)', async () => {
    const adapter = simularServidor({})

    await obtenerProximaEntrega(9)

    expect(adapter.mock.calls[0]![0].params).toEqual({ cliente: 9 })
  })

  it('crearPedido a nombre de un cliente manda el cliente', async () => {
    const adapter = simularServidor({ id: 1 })

    await crearPedido({ cliente: 9, items: [{ producto: 3, cantidad: 2 }] })

    expect(JSON.parse(adapter.mock.calls[0]![0].data as string)).toEqual({
      cliente: 9,
      items: [{ producto: 3, cantidad: 2 }],
    })
  })

  it('obtenerProximaEntrega usa su ruta', async () => {
    const adapter = simularServidor({ fecha_entrega: '2026-12-08' })

    const entrega = await obtenerProximaEntrega()

    expect(adapter.mock.calls[0]![0].url).toBe('/pedidos/proxima-entrega/')
    expect(adapter.mock.calls[0]![0].params).toEqual({})
    expect(entrega.fecha_entrega).toBe('2026-12-08')
  })

  it('listarPedidos manda los filtros de la distribuidora', async () => {
    const adapter = simularServidor({ count: 0, next: null, previous: null, results: [] })

    await listarPedidos({
      fecha_desde: '2026-12-08',
      fecha_hasta: '2026-12-08',
      zona: 3,
      cliente: 5,
      search: '  rosa ',
      page_size: 50,
    })
    await listarPedidos({ search: '   ' })

    expect(adapter.mock.calls[0]![0].params).toEqual({
      fecha_desde: '2026-12-08',
      fecha_hasta: '2026-12-08',
      zona: 3,
      cliente: 5,
      search: 'rosa',
      page_size: 50,
    })
    expect(adapter.mock.calls[1]![0].params).toEqual({})
  })

  it('obtenerPanel manda solo los filtros elegidos', async () => {
    const adapter = simularServidor({ fecha: '2026-12-08' })

    const panel = await obtenerPanel()
    await obtenerPanel({ fecha: '2026-12-11', zona: 2, estado: 'DESPACHADO' })

    expect(adapter.mock.calls[0]![0].url).toBe('/pedidos/panel/')
    expect(adapter.mock.calls[0]![0].params).toEqual({})
    expect(adapter.mock.calls[1]![0].params).toEqual({
      fecha: '2026-12-11',
      zona: 2,
      estado: 'DESPACHADO',
    })
    expect(panel.fecha).toBe('2026-12-08')
  })

  it('cambiarEstado manda el estado y el motivo al pedido', async () => {
    const adapter = simularServidor({ id: 7, estado: 'NO_ENTREGADO' })

    await cambiarEstado(7, 'NO_ENTREGADO', 'Local cerrado')

    const config = adapter.mock.calls[0]![0]
    expect(config.method).toBe('post')
    expect(config.url).toBe('/pedidos/7/estado/')
    expect(JSON.parse(config.data as string)).toEqual({
      estado: 'NO_ENTREGADO',
      motivo: 'Local cerrado',
    })
  })

  it('cambiarEstadoMasivo manda los ids y el estado', async () => {
    const adapter = simularServidor([])

    await cambiarEstadoMasivo([3, 4], 'EN_PREPARACION')

    const config = adapter.mock.calls[0]![0]
    expect(config.url).toBe('/pedidos/estado-masivo/')
    expect(JSON.parse(config.data as string)).toEqual({ ids: [3, 4], estado: 'EN_PREPARACION' })
  })

  it('pedidosQueNoPuedenCambiar lee la lista del 409 del masivo', () => {
    const fallido = {
      id: 4,
      numero: 'A-1004',
      estado_actual: 'DESPACHADO',
      permitidos: ['ENTREGADO', 'NO_ENTREGADO'],
    }
    const error = errorHttp(409, { codigo: 'RN-10', detalle: '…', pedidos: [fallido, { id: 'x' }] })

    expect(pedidosQueNoPuedenCambiar(error)).toEqual([fallido])
    expect(pedidosQueNoPuedenCambiar(errorHttp(409, { codigo: 'RN-10', detalle: '…' }))).toEqual([])
    expect(pedidosQueNoPuedenCambiar(errorHttp(400, { pedidos: [fallido] }))).toEqual([])
    expect(pedidosQueNoPuedenCambiar(new Error('x'))).toEqual([])
  })
})
