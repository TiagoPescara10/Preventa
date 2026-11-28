import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { MENSAJES } from '../errores'
import { crearQueryClient } from '../queryClient'

vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const config = { headers: new AxiosHeaders() } as InternalAxiosRequestConfig

function errorHttp(status: number, data?: unknown) {
  return new AxiosError(`HTTP ${status}`, AxiosError.ERR_BAD_REQUEST, config, null, {
    status,
    data,
    statusText: String(status),
    headers: new AxiosHeaders(),
    config,
  })
}

beforeEach(() => {
  vi.mocked(toast.error).mockClear()
})

describe('crearQueryClient', () => {
  it('muestra un toast de error cuando falla una query', async () => {
    const client = crearQueryClient()

    await client
      .fetchQuery({ queryKey: ['x'], queryFn: () => Promise.reject(errorHttp(404)) })
      .catch(() => {})

    expect(toast.error).toHaveBeenCalledWith(MENSAJES.noEncontrado, expect.anything())
  })

  it('muestra un toast de error cuando falla una mutacion, con el codigo RN', async () => {
    const client = crearQueryClient()
    const mutacion = client.getMutationCache().build(client, {
      mutationFn: () =>
        Promise.reject(errorHttp(409, { codigo: 'RN-10', detalle: 'Transición no permitida.' })),
    })

    await mutacion.execute(undefined).catch(() => {})

    expect(toast.error).toHaveBeenCalledWith('Transición no permitida.', {
      id: 'Transición no permitida.',
      description: 'RN-10',
    })
  })

  it('no muestra toast con meta.silenciarError', async () => {
    const client = crearQueryClient()

    await client
      .fetchQuery({
        queryKey: ['y'],
        queryFn: () => Promise.reject(errorHttp(400, { email: ['Requerido.'] })),
        meta: { silenciarError: true },
      })
      .catch(() => {})

    expect(toast.error).not.toHaveBeenCalled()
  })

  it('no muestra toast para un 401 (lo maneja la sesion expirada)', async () => {
    const client = crearQueryClient()

    await client
      .fetchQuery({ queryKey: ['z'], queryFn: () => Promise.reject(errorHttp(401)) })
      .catch(() => {})

    expect(toast.error).not.toHaveBeenCalled()
  })
})
