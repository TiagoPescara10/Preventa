import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { listarCatalogo, listarCategoriasCatalogo, listarListasCatalogo } from '../catalogo'
import { api } from '../client'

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

describe('api del catálogo', () => {
  it('listarCatalogo manda solo los filtros con valor', async () => {
    const adapter = simularServidor({ count: 0, next: null, previous: null, results: [] })

    await listarCatalogo({ lista: 3, search: ' yer ', categoria: 2, con_stock: true, page: 2 })
    await listarCatalogo({ search: '  ', con_stock: false, page: 1 })

    const [primera, segunda] = adapter.mock.calls.map(([c]) => c)
    expect([primera.method, primera.url]).toEqual(['get', '/catalogo/'])
    expect(primera.params).toEqual({
      lista: 3,
      search: 'yer',
      categoria: 2,
      con_stock: true,
      page: 2,
    })
    expect(segunda.params).toEqual({})
  })

  it('categorías con y sin lista, y listas para elegir', async () => {
    const adapter = simularServidor([])

    await listarCategoriasCatalogo(3)
    await listarCategoriasCatalogo()
    await listarListasCatalogo()

    expect(adapter.mock.calls.map(([c]) => [c.method, c.url, c.params ?? null])).toEqual([
      ['get', '/catalogo/categorias/', { lista: 3 }],
      ['get', '/catalogo/categorias/', {}],
      ['get', '/catalogo/listas/', null],
    ])
  })
})
