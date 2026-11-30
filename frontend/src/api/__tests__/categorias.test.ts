import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  activarCategoria,
  crearCategoria,
  desactivarCategoria,
  editarCategoria,
  listarCategorias,
} from '../categorias'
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

describe('api de categorías', () => {
  it('listarCategorias manda el filtro de estado solo si hay', async () => {
    const adapter = simularServidor([])

    await listarCategorias({ activo: false })
    await listarCategorias()

    const [primera, segunda] = adapter.mock.calls.map(([c]) => c)
    expect(primera.method).toBe('get')
    expect(primera.url).toBe('/categorias/')
    expect(primera.params).toEqual({ activo: false })
    expect(segunda.params).toEqual({})
  })

  it('crear, editar, activar y desactivar usan las rutas del backend', async () => {
    const adapter = simularServidor({ id: 4 })

    await crearCategoria({ nombre: 'Bebidas' })
    await editarCategoria(4, { nombre: 'Gaseosas' })
    await desactivarCategoria(4)
    await activarCategoria(4)

    expect(adapter.mock.calls.map(([c]) => [c.method, c.url, c.data])).toEqual([
      ['post', '/categorias/', JSON.stringify({ nombre: 'Bebidas' })],
      ['patch', '/categorias/4/', JSON.stringify({ nombre: 'Gaseosas' })],
      ['post', '/categorias/4/desactivar/', undefined],
      ['post', '/categorias/4/activar/', undefined],
    ])
  })
})
