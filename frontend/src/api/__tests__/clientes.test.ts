import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  activarCliente,
  crearCliente,
  desactivarCliente,
  editarCliente,
  listarClientes,
  obtenerCliente,
} from '../clientes'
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

describe('api de clientes', () => {
  it('listarClientes manda solo los filtros con valor', async () => {
    const adapter = simularServidor({ count: 0, next: null, previous: null, results: [] })

    await listarClientes({ search: ' rosa ', zona: 3, activo: true, page: 2 })
    await listarClientes({ search: '  ', page: 1 })

    const [primera, segunda] = adapter.mock.calls.map(([c]) => c)
    expect(primera.method).toBe('get')
    expect(primera.url).toBe('/clientes/')
    expect(primera.params).toEqual({ search: 'rosa', zona: 3, activo: true, page: 2 })
    expect(segunda.params).toEqual({})
  })

  it('obtenerCliente pide el comercio por id', async () => {
    const adapter = simularServidor({ id: 4 })

    await obtenerCliente(4)

    expect(adapter.mock.calls[0]![0].url).toBe('/clientes/4/')
  })

  it('crear, editar, activar y desactivar usan las rutas del backend', async () => {
    const adapter = simularServidor({ id: 4 })
    const datos = {
      razon_social: 'Rosa Gómez S.R.L.',
      nombre_fantasia: 'Almacén Doña Rosa',
      cuit: '30-71234567-1',
      direccion: 'San Martín 450',
      localidad: 'Villa María',
      telefono: '0353 452-1234',
      zona: 1,
      lista_precios: 2,
    }

    await crearCliente(datos)
    await editarCliente(4, { telefono: '351 555-0000' })
    await desactivarCliente(4)
    await activarCliente(4)

    expect(adapter.mock.calls.map(([c]) => [c.method, c.url])).toEqual([
      ['post', '/clientes/'],
      ['patch', '/clientes/4/'],
      ['post', '/clientes/4/desactivar/'],
      ['post', '/clientes/4/activar/'],
    ])
    expect(JSON.parse(adapter.mock.calls[0][0].data)).toEqual(datos)
  })
})
