import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api } from '../client'
import {
  activarLista,
  crearLista,
  desactivarLista,
  editarLista,
  guardarPrecios,
  listarListas,
  listarPrecios,
  obtenerLista,
} from '../listasPrecios'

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

describe('api de listas de precios', () => {
  it('listarListas manda activo solo si viene', async () => {
    const adapter = simularServidor([])

    await listarListas()
    await listarListas({ activo: false })

    const [todas, inactivas] = adapter.mock.calls.map(([c]) => c)
    expect([todas.method, todas.url, todas.params]).toEqual(['get', '/listas-precios/', {}])
    expect(inactivas.params).toEqual({ activo: false })
  })

  it('alta, detalle, edición y cambio de estado usan sus rutas', async () => {
    const adapter = simularServidor({ id: 4, nombre: 'Kioscos' })

    await obtenerLista(4)
    await crearLista({ nombre: 'Kioscos' })
    await editarLista(4, { nombre: 'Kioscos 2' })
    await desactivarLista(4)
    await activarLista(4)

    expect(adapter.mock.calls.map(([c]) => [c.method, c.url])).toEqual([
      ['get', '/listas-precios/4/'],
      ['post', '/listas-precios/'],
      ['patch', '/listas-precios/4/'],
      ['post', '/listas-precios/4/desactivar/'],
      ['post', '/listas-precios/4/activar/'],
    ])
    expect(JSON.parse(adapter.mock.calls[2][0].data)).toEqual({ nombre: 'Kioscos 2' })
  })

  it('listarPrecios manda solo los filtros con valor (con_precio false incluido)', async () => {
    const adapter = simularServidor({ count: 0, next: null, previous: null, results: [] })

    await listarPrecios(4, { search: ' yer ', con_precio: false, page: 2 })
    await listarPrecios(4, { search: '  ', page: 1 })

    const [primera, segunda] = adapter.mock.calls.map(([c]) => c)
    expect([primera.method, primera.url]).toEqual(['get', '/listas-precios/4/precios/'])
    expect(primera.params).toEqual({ search: 'yer', con_precio: false, page: 2 })
    expect(segunda.params).toEqual({})
  })

  it('guardarPrecios hace un PATCH masivo con null para quitar', async () => {
    const adapter = simularServidor({ guardados: 1, quitados: 1 })
    const cambios = [
      { producto: 11, precio: '38500.50' },
      { producto: 12, precio: null },
    ]

    expect(await guardarPrecios(4, cambios)).toEqual({ guardados: 1, quitados: 1 })

    const [config] = adapter.mock.calls[0]
    expect([config.method, config.url]).toEqual(['patch', '/listas-precios/4/precios/'])
    expect(JSON.parse(config.data)).toEqual({ precios: cambios })
  })
})
