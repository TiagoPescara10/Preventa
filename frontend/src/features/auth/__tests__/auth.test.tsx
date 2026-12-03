import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as authApi from '../../../api/auth'
import { MENSAJES } from '../../../lib/errores'
import { crearQueryClient } from '../../../lib/queryClient'
import { rutas } from '../../../routes/router'
import { esperarSinViolaciones } from '../../../test/axe'
import type { Rol, Usuario } from '../../../types/usuario'
import { AuthProvider } from '../AuthProvider'

vi.mock('../../../api/auth', () => ({
  login: vi.fn(),
  logout: vi.fn(),
  refresh: vi.fn(),
  me: vi.fn(),
}))

// Se captura el listener para simular que el interceptor avisa una sesión expirada.
let avisarSesionExpirada: () => void = () => {}
vi.mock('../../../api/client', () => ({
  onSesionExpirada: (listener: () => void) => {
    avisarSesionExpirada = listener
    return () => {}
  },
}))

vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(authApi)

function usuarioCon(rol: Rol): Usuario {
  return { id: 1, email: 'ana@example.com', nombre: 'Ana Pérez', rol, comercio: null }
}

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

function sinSesion() {
  api.refresh.mockRejectedValue(errorHttp(401, { detail: 'Falta el refresh token.' }))
}

function conSesion(usuario: Usuario) {
  api.refresh.mockResolvedValue('access')
  api.me.mockResolvedValue(usuario)
}

function renderApp(ruta = '/login') {
  const router = createMemoryRouter(rutas, { initialEntries: [ruta] })
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  )
  return router
}

async function completarLogin(email = 'ana@example.com', password = 'secreta123') {
  const user = userEvent.setup()
  await user.type(await screen.findByLabelText('Email'), email)
  await user.type(screen.getByLabelText('Contraseña'), password)
  await user.click(screen.getByRole('button', { name: 'Ingresar' }))
  return user
}

beforeEach(() => {
  vi.clearAllMocks()
  api.logout.mockResolvedValue()
})

describe('formulario de login', () => {
  beforeEach(sinSesion)

  it('valida email y contraseña con mensajes debajo de cada campo', async () => {
    renderApp()
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Ingresar' }))

    expect(await screen.findByText('Ingresá un email válido')).toBeInTheDocument()
    expect(screen.getByText('Ingresá tu contraseña')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true')
    expect(screen.getByLabelText('Email')).toHaveAccessibleDescription('Ingresá un email válido')
    expect(api.login).not.toHaveBeenCalled()
  })

  it('rechaza un email con formato invalido', async () => {
    renderApp()

    await completarLogin('ana@', 'secreta123')

    expect(await screen.findByText('Ingresá un email válido')).toBeInTheDocument()
    expect(screen.queryByText('Ingresá tu contraseña')).not.toBeInTheDocument()
    expect(api.login).not.toHaveBeenCalled()
  })

  it('deshabilita el boton y muestra el indicador mientras envia', async () => {
    let resolver: (valor: authApi.RespuestaLogin) => void = () => {}
    api.login.mockReturnValue(new Promise((resolve) => (resolver = resolve)))
    renderApp()

    await completarLogin()

    const boton = await screen.findByRole('button', { name: 'Ingresando…' })
    expect(boton).toBeDisabled()

    resolver({ access: 'a', usuario: usuarioCon('ADMIN') })
    expect(await screen.findByRole('heading', { name: 'Panel de pedidos' })).toBeInTheDocument()
  })

  it('con credenciales invalidas muestra el error debajo del formulario y no un toast', async () => {
    api.login.mockRejectedValue(
      errorHttp(401, {
        detail: 'No se encontró una cuenta de usuario activa con las credenciales dadas',
      }),
    )
    renderApp()

    await completarLogin('ana@example.com', 'incorrecta')

    expect(await screen.findByRole('alert')).toHaveTextContent(MENSAJES.credenciales)
    expect(screen.getByRole('button', { name: 'Ingresar' })).toBeEnabled()
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('al pasar el límite de intentos muestra cuánto esperar debajo del formulario', async () => {
    const detalle = 'Demasiados intentos de inicio de sesión. Probá de nuevo en 12 minutos.'
    api.login.mockRejectedValue(errorHttp(429, { detail: detalle }))
    renderApp()

    await completarLogin()

    expect(await screen.findByRole('alert')).toHaveTextContent(detalle)
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('un error de red tambien se muestra debajo del formulario', async () => {
    api.login.mockRejectedValue(new AxiosError('Network Error', AxiosError.ERR_NETWORK, config))
    renderApp()

    await completarLogin()

    expect(await screen.findByRole('alert')).toHaveTextContent(MENSAJES.red)
    expect(toast.error).not.toHaveBeenCalled()
  })
})

describe('presentacion del login', () => {
  beforeEach(sinSesion)

  it('muestra el logo de Preventa con texto alternativo y reserva su lugar', async () => {
    renderApp()

    const logo = await screen.findByRole('img', { name: 'Preventa' })
    expect(logo).toHaveAttribute('width')
    expect(logo).toHaveAttribute('height')
  })

  it('explica qué es Preventa con un título y una bajada', async () => {
    renderApp()

    expect(
      await screen.findByRole('heading', {
        level: 1,
        name: 'Los pedidos de tu almacén, directo a la distribuidora',
      }),
    ).toBeInTheDocument()
    expect(screen.getByText(/antes del horario de corte/)).toBeInTheDocument()
  })

  it('el formulario queda en su propia sección con el título Iniciar sesión', async () => {
    renderApp()

    const seccion = await screen.findByRole('region', { name: 'Iniciar sesión' })
    expect(
      within(seccion).getByRole('heading', { level: 2, name: 'Iniciar sesión' }),
    ).toBeInTheDocument()
    expect(within(seccion).getByLabelText('Email')).toBeInTheDocument()
  })

  it('en escritorio, la marca va a la izquierda y el formulario a la derecha', async () => {
    renderApp()

    const formulario = await screen.findByRole('region', { name: 'Iniciar sesión' })
    const marca = screen.getByRole('heading', { level: 1 }).closest('header')!
    // En el DOM la marca va primero: así se lee en celular y con lector de pantalla.
    expect(marca.compareDocumentPosition(formulario)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
    // Desde lg, las columnas se ubican con la grilla.
    expect(marca).toHaveClass('lg:col-start-1')
    expect(formulario.parentElement).toHaveClass('lg:col-start-2')
    expect(screen.getByRole('contentinfo')).toHaveClass('lg:col-start-1')
  })

  it('firma al pie: Un producto de PB DevHouse', async () => {
    renderApp()

    const pie = await screen.findByRole('contentinfo')
    expect(pie).toHaveTextContent('Un producto de PB DevHouse')
  })
})

describe('redireccion despues del login', () => {
  beforeEach(sinSesion)

  it.each([
    ['ADMIN', '/panel', 'Panel de pedidos'],
    ['OPERADOR', '/panel', 'Panel de pedidos'],
    ['CLIENTE', '/catalogo', 'Catálogo'],
  ] as const)('%s va a %s', async (rol, ruta, titulo) => {
    api.login.mockResolvedValue({ access: 'a', usuario: usuarioCon(rol) })
    const router = renderApp()

    await completarLogin()

    expect(await screen.findByRole('heading', { name: titulo })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe(ruta)
    expect(api.login).toHaveBeenCalledWith({ email: 'ana@example.com', password: 'secreta123' })
  })

  it('vuelve a la ruta que intentaba abrir', async () => {
    api.login.mockResolvedValue({ access: 'a', usuario: usuarioCon('CLIENTE') })
    const router = renderApp('/mis-pedidos')

    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    await completarLogin()

    expect(await screen.findByRole('heading', { name: 'Mis pedidos' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/mis-pedidos')
  })

  it('si la ruta pedida no es de su rol, va al inicio de su rol', async () => {
    api.login.mockResolvedValue({ access: 'a', usuario: usuarioCon('CLIENTE') })
    const router = renderApp('/panel')

    await completarLogin()

    expect(await screen.findByRole('heading', { name: 'Catálogo' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/catalogo')
  })
})

describe('recuperacion de sesion al cargar', () => {
  it('muestra un estado de carga y despues la pantalla pedida, sin pasar por el login', async () => {
    let resolverMe: (usuario: Usuario) => void = () => {}
    api.refresh.mockResolvedValue('access')
    api.me.mockReturnValue(new Promise((resolve) => (resolverMe = resolve)))
    renderApp('/panel')

    expect(await screen.findByRole('status')).toHaveTextContent('Cargando…')
    expect(screen.queryByRole('heading', { name: 'Iniciar sesión' })).not.toBeInTheDocument()

    resolverMe(usuarioCon('OPERADOR'))

    expect(await screen.findByRole('heading', { name: 'Panel de pedidos' })).toBeInTheDocument()
    expect(api.refresh).toHaveBeenCalled()
    expect(screen.queryByRole('heading', { name: 'Iniciar sesión' })).not.toBeInTheDocument()
  })

  it('si el refresh falla muestra el login', async () => {
    sinSesion()
    renderApp('/panel')

    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    expect(api.me).not.toHaveBeenCalled()
  })

  it('con sesion, entrar a /login redirige al inicio de su rol', async () => {
    conSesion(usuarioCon('CLIENTE'))
    const router = renderApp('/login')

    expect(await screen.findByRole('heading', { name: 'Catálogo' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/catalogo')
  })

  it('/ redirige al inicio del rol', async () => {
    conSesion(usuarioCon('ADMIN'))
    const router = renderApp('/')

    expect(await screen.findByRole('heading', { name: 'Panel de pedidos' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/panel')
  })
})

describe('logout y sesion expirada', () => {
  it('cerrar sesion llama al logout y vuelve al login', async () => {
    conSesion(usuarioCon('ADMIN'))
    const router = renderApp('/catalogo')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Cerrar sesión' }))

    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    expect(api.logout).toHaveBeenCalledOnce()
    expect(router.state.location.pathname).toBe('/login')
    expect(router.state.location.state).toBeNull()
  })

  it('despues de cerrar sesion, el siguiente login va al inicio y no a la ruta anterior', async () => {
    conSesion(usuarioCon('ADMIN'))
    const router = renderApp('/catalogo')
    const user = userEvent.setup()
    await user.click(await screen.findByRole('button', { name: 'Cerrar sesión' }))
    api.login.mockResolvedValue({ access: 'a', usuario: usuarioCon('ADMIN') })

    await completarLogin()

    expect(await screen.findByRole('heading', { name: 'Panel de pedidos' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/panel')
  })

  it('si el logout falla en el servidor, la sesion local se cierra igual', async () => {
    conSesion(usuarioCon('CLIENTE'))
    api.logout.mockRejectedValue(errorHttp(500))
    renderApp('/catalogo')
    const user = userEvent.setup()

    await user.click(await screen.findByRole('button', { name: 'Cerrar sesión' }))

    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    expect(toast.warning).toHaveBeenCalled()
  })

  it('cuando la sesion expira limpia el usuario, avisa y lleva al login', async () => {
    conSesion(usuarioCon('CLIENTE'))
    const router = renderApp('/mis-pedidos')
    expect(await screen.findByRole('heading', { name: 'Mis pedidos' })).toBeInTheDocument()

    avisarSesionExpirada()

    expect(await screen.findByRole('heading', { name: 'Iniciar sesión' })).toBeInTheDocument()
    expect(toast.warning).toHaveBeenCalledWith(MENSAJES.noAutenticado, expect.anything())
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
    expect(screen.queryByRole('button', { name: 'Cerrar sesión' })).not.toBeInTheDocument()
  })
})

describe('accesibilidad del login (axe-core)', () => {
  beforeEach(sinSesion)

  it('sin violaciones vacío, con errores de validación y con credenciales incorrectas', async () => {
    renderApp()
    await screen.findByRole('button', { name: 'Ingresar' })
    await esperarSinViolaciones()

    const user = userEvent.setup()
    await user.click(screen.getByRole('button', { name: 'Ingresar' }))
    await screen.findByText('Ingresá un email válido')
    await esperarSinViolaciones()

    api.login.mockRejectedValue(errorHttp(401, { detail: 'Email o contraseña incorrectos.' }))
    await user.type(screen.getByLabelText('Email'), 'ana@example.com')
    await user.type(screen.getByLabelText('Contraseña'), 'incorrecta')
    await user.click(screen.getByRole('button', { name: 'Ingresar' }))
    await screen.findByRole('alert')
    await esperarSinViolaciones()
  })
})
