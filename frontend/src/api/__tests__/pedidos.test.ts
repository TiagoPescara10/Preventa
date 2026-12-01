import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api } from '../client'
import { crearPedido, obtenerPedido, obtenerProximaEntrega } from '../pedidos'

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

  it('obtenerPedido pide el detalle por id', async () => {
    const adapter = simularServidor({ id: 7 })

    await obtenerPedido(7)

    expect(adapter.mock.calls[0]![0].url).toBe('/pedidos/7/')
  })

  it('obtenerProximaEntrega usa su ruta', async () => {
    const adapter = simularServidor({ fecha_entrega: '2026-12-08' })

    const entrega = await obtenerProximaEntrega()

    expect(adapter.mock.calls[0]![0].url).toBe('/pedidos/proxima-entrega/')
    expect(entrega.fecha_entrega).toBe('2026-12-08')
  })
})
