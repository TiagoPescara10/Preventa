import {
  AxiosError,
  AxiosHeaders,
  type AxiosAdapter,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { login, logout, me } from '../auth'
import { api, getAccessToken, onSesionExpirada, RUTAS_AUTH, setAccessToken } from '../client'

type Respuesta = { status: number; data?: unknown }
type Manejador = (config: InternalAxiosRequestConfig) => Respuesta | Promise<Respuesta>

const adapterOriginal = api.defaults.adapter

/** Capa HTTP falsa: resuelve como axios (rechaza con AxiosError si el status es >= 400). */
function simularServidor(manejador: Manejador) {
  const adapter = vi.fn<AxiosAdapter>(async (config) => {
    const { status, data } = await manejador(config)
    const response: AxiosResponse = {
      status,
      data,
      statusText: String(status),
      headers: new AxiosHeaders(),
      config,
    }
    if (status >= 400) {
      throw new AxiosError(`HTTP ${status}`, AxiosError.ERR_BAD_REQUEST, config, null, response)
    }
    return response
  })
  api.defaults.adapter = adapter
  return adapter
}

function llamadasA(adapter: ReturnType<typeof simularServidor>, url: string) {
  return adapter.mock.calls.filter(([config]) => config.url === url)
}

function autorizacion(config: InternalAxiosRequestConfig) {
  return config.headers.Authorization
}

const usuario = { id: 1, email: 'admin@preventa.test', nombre: 'Admin', rol: 'ADMIN' }

beforeEach(() => {
  setAccessToken(null)
})

afterEach(() => {
  api.defaults.adapter = adapterOriginal
})

describe('cliente axios', () => {
  it('manda las requests con credenciales y el access token en memoria', async () => {
    const adapter = simularServidor(() => ({ status: 200, data: usuario }))
    setAccessToken('token-1')

    await me()

    const [config] = adapter.mock.calls[0]
    expect(config.withCredentials).toBe(true)
    expect(autorizacion(config)).toBe('Bearer token-1')
  })

  it('no guarda el token en localStorage', async () => {
    simularServidor(() => ({ status: 200, data: { access: 'token-login', usuario } }))

    await login({ email: usuario.email, password: 'secreta' })

    expect(getAccessToken()).toBe('token-login')
    expect(localStorage.length).toBe(0)
  })
})

describe('interceptor de refresh', () => {
  it('ante un 401 refresca una vez y reintenta la request original', async () => {
    setAccessToken('vencido')
    const adapter = simularServidor((config) => {
      if (config.url === RUTAS_AUTH.refresh) return { status: 200, data: { access: 'nuevo' } }
      return autorizacion(config) === 'Bearer nuevo'
        ? { status: 200, data: usuario }
        : { status: 401, data: { detail: 'Token inválido.' } }
    })

    await expect(me()).resolves.toEqual(usuario)

    expect(llamadasA(adapter, RUTAS_AUTH.refresh)).toHaveLength(1)
    expect(llamadasA(adapter, RUTAS_AUTH.me)).toHaveLength(2)
    expect(getAccessToken()).toBe('nuevo')
  })

  it('si el refresh falla limpia la sesion, avisa y rechaza la request', async () => {
    setAccessToken('vencido')
    const listener = vi.fn()
    const desuscribir = onSesionExpirada(listener)
    const adapter = simularServidor((config) =>
      config.url === RUTAS_AUTH.refresh
        ? { status: 401, data: { detail: 'Refresh token inválido o expirado.' } }
        : { status: 401, data: { detail: 'Token inválido.' } },
    )

    const error = await me().catch((e: unknown) => e)

    expect(error).toBeInstanceOf(AxiosError)
    expect((error as AxiosError).response?.status).toBe(401)
    expect(getAccessToken()).toBeNull()
    expect(listener).toHaveBeenCalledOnce()
    expect(llamadasA(adapter, RUTAS_AUTH.refresh)).toHaveLength(1)
    expect(llamadasA(adapter, RUTAS_AUTH.me)).toHaveLength(1)
    desuscribir()
  })

  it('varios 401 simultaneos comparten un unico refresh', async () => {
    setAccessToken('vencido')
    let resolverRefresh: () => void = () => {}
    const refreshPendiente = new Promise<void>((resolve) => (resolverRefresh = resolve))

    const adapter = simularServidor(async (config) => {
      if (config.url === RUTAS_AUTH.refresh) {
        await refreshPendiente
        return { status: 200, data: { access: 'nuevo' } }
      }
      return autorizacion(config) === 'Bearer nuevo'
        ? { status: 200, data: { url: config.url } }
        : { status: 401 }
    })

    const requests = Promise.all([api.get('/a/'), api.get('/b/'), api.get('/c/')])
    await vi.waitFor(() => expect(llamadasA(adapter, RUTAS_AUTH.refresh)).toHaveLength(1))
    resolverRefresh()
    const respuestas = await requests

    expect(respuestas.map((r) => r.data.url)).toEqual(['/a/', '/b/', '/c/'])
    expect(llamadasA(adapter, RUTAS_AUTH.refresh)).toHaveLength(1)
  })

  it('una request que falla despues de un refresh ya hecho reintenta sin refrescar otra vez', async () => {
    setAccessToken('vencido')
    let liberarLenta: () => void = () => {}
    const lentaPendiente = new Promise<void>((resolve) => (liberarLenta = resolve))

    const adapter = simularServidor(async (config) => {
      if (config.url === RUTAS_AUTH.refresh) return { status: 200, data: { access: 'nuevo' } }
      if (config.url === '/lenta/' && autorizacion(config) === 'Bearer vencido') {
        await lentaPendiente
      }
      return autorizacion(config) === 'Bearer nuevo' ? { status: 200, data: 'ok' } : { status: 401 }
    })

    const lenta = api.get('/lenta/')
    await api.get('/rapida/') // dispara y completa el refresh
    liberarLenta()

    await expect(lenta).resolves.toMatchObject({ data: 'ok' })
    expect(llamadasA(adapter, RUTAS_AUTH.refresh)).toHaveLength(1)
  })

  it('no reintenta mas de una vez si el reintento tambien da 401', async () => {
    const listener = vi.fn()
    const desuscribir = onSesionExpirada(listener)
    const adapter = simularServidor((config) =>
      config.url === RUTAS_AUTH.refresh
        ? { status: 200, data: { access: 'nuevo' } }
        : { status: 401 },
    )

    await expect(api.get('/x/')).rejects.toBeInstanceOf(AxiosError)

    expect(llamadasA(adapter, '/x/')).toHaveLength(2)
    expect(llamadasA(adapter, RUTAS_AUTH.refresh)).toHaveLength(1)
    expect(listener).not.toHaveBeenCalled()
    desuscribir()
  })

  it('un 401 del login no dispara el refresh', async () => {
    const adapter = simularServidor(() => ({
      status: 401,
      data: { detail: 'No se encontró una cuenta de usuario activa con las credenciales dadas' },
    }))

    await expect(login({ email: 'x@x.test', password: 'mal' })).rejects.toBeInstanceOf(AxiosError)

    expect(llamadasA(adapter, RUTAS_AUTH.refresh)).toHaveLength(0)
  })

  it('logout limpia el token aunque el servidor falle', async () => {
    setAccessToken('token-1')
    simularServidor(() => ({ status: 500 }))

    await expect(logout()).rejects.toBeInstanceOf(AxiosError)

    expect(getAccessToken()).toBeNull()
  })
})
