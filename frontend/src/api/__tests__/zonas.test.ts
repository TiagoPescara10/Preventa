import { type AxiosAdapter, AxiosHeaders } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api } from '../client'
import { activarZona, crearZona, desactivarZona, editarZona, listarZonas } from '../zonas'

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

describe('api de zonas', () => {
  it('listarZonas manda el filtro activo solo si tiene valor', async () => {
    const adapter = simularServidor([])

    await listarZonas({ activo: false })
    await listarZonas()

    const [conFiltro, sinFiltro] = adapter.mock.calls.map(([c]) => c)
    expect(conFiltro.method).toBe('get')
    expect(conFiltro.url).toBe('/zonas/')
    expect(conFiltro.params).toEqual({ activo: false })
    expect(sinFiltro.params).toEqual({})
  })

  it('crear, editar, activar y desactivar usan las rutas del backend', async () => {
    const adapter = simularServidor({ id: 3 })
    const datos = {
      nombre: 'Zona Norte',
      dias_reparto: [1, 4] as const,
      hora_corte: '18:00',
      monto_minimo: '150000.00',
    }

    await crearZona({ ...datos, dias_reparto: [...datos.dias_reparto] })
    await editarZona(3, { hora_corte: '17:30' })
    await desactivarZona(3)
    await activarZona(3)

    const llamadas = adapter.mock.calls.map(([c]) => [c.method, c.url])
    expect(llamadas).toEqual([
      ['post', '/zonas/'],
      ['patch', '/zonas/3/'],
      ['post', '/zonas/3/desactivar/'],
      ['post', '/zonas/3/activar/'],
    ])
    expect(JSON.parse(adapter.mock.calls[0][0].data)).toEqual({ ...datos, dias_reparto: [1, 4] })
    expect(JSON.parse(adapter.mock.calls[1][0].data)).toEqual({ hora_corte: '17:30' })
  })
})
