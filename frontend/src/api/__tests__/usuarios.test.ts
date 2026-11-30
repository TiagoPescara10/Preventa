import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api } from '../client'
import {
  activarUsuario,
  crearUsuario,
  desactivarUsuario,
  editarUsuario,
  listarUsuarios,
} from '../usuarios'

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

describe('api de usuarios', () => {
  it('listarUsuarios manda solo los filtros con valor', async () => {
    const adapter = simularServidor({ count: 0, next: null, previous: null, results: [] })

    await listarUsuarios({ search: '  ana ', rol: 'CLIENTE', activo: false, page: 2 })
    await listarUsuarios({ search: '   ', page: 1 })

    const [primera, segunda] = adapter.mock.calls.map(([c]) => c)
    expect(primera.method).toBe('get')
    expect(primera.url).toBe('/usuarios/')
    expect(primera.params).toEqual({ search: 'ana', rol: 'CLIENTE', activo: false, page: 2 })
    expect(segunda.params).toEqual({})
  })

  it('crear, editar, activar y desactivar usan el metodo y la ruta del backend', async () => {
    const adapter = simularServidor({ id: 7 })

    await crearUsuario({
      email: 'a@b.com',
      nombre: 'A',
      rol: 'OPERADOR',
      cliente: null,
      password: 'x',
    })
    await editarUsuario(7, { nombre: 'B' })
    await desactivarUsuario(7)
    await activarUsuario(7)

    const llamadas = adapter.mock.calls.map(([c]) => `${c.method?.toUpperCase()} ${c.url}`)
    expect(llamadas).toEqual([
      'POST /usuarios/',
      'PATCH /usuarios/7/',
      'POST /usuarios/7/desactivar/',
      'POST /usuarios/7/activar/',
    ])
    expect(JSON.parse(adapter.mock.calls[1][0].data)).toEqual({ nombre: 'B' })
  })
})
