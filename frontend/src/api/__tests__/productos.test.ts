import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api } from '../client'
import {
  activarProducto,
  actualizarStock,
  crearProducto,
  desactivarProducto,
  editarProducto,
  listarProductos,
} from '../productos'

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

describe('api de productos', () => {
  it('listarProductos manda solo los filtros con valor', async () => {
    const adapter = simularServidor({ count: 0, next: null, previous: null, results: [] })

    await listarProductos({ search: ' gal ', categoria: 3, activo: true, page: 2 })
    await listarProductos({ search: '  ', page: 1 })

    const [primera, segunda] = adapter.mock.calls.map(([c]) => c)
    expect(primera.method).toBe('get')
    expect(primera.url).toBe('/productos/')
    expect(primera.params).toEqual({ search: 'gal', categoria: 3, activo: true, page: 2 })
    expect(segunda.params).toEqual({})
  })

  it('crear, editar, stock, activar y desactivar usan las rutas del backend', async () => {
    const adapter = simularServidor({ id: 7 })
    const datos = {
      codigo: 'GAL-001',
      nombre: 'Galletitas de agua',
      presentacion: 'Bulto x20',
      categoria: 2,
    }

    await crearProducto({ ...datos, stock_disponible: 40 })
    await editarProducto(7, { nombre: 'Galletitas' })
    await actualizarStock(7, 0)
    await desactivarProducto(7)
    await activarProducto(7)

    expect(adapter.mock.calls.map(([c]) => [c.method, c.url, c.data])).toEqual([
      ['post', '/productos/', JSON.stringify({ ...datos, stock_disponible: 40 })],
      ['patch', '/productos/7/', JSON.stringify({ nombre: 'Galletitas' })],
      ['post', '/productos/7/stock/', JSON.stringify({ stock_disponible: 0 })],
      ['post', '/productos/7/desactivar/', undefined],
      ['post', '/productos/7/activar/', undefined],
    ])
  })
})
