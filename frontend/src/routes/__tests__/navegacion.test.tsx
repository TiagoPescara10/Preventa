import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as authApi from '../../api/auth'
import { AuthProvider } from '../../features/auth/AuthProvider'
import { guardarCarrito } from '../../features/carrito/almacenamiento'
import { crearQueryClient } from '../../lib/queryClient'
import type { Rol } from '../../types/usuario'
import { inicioPorRol, MENU_POR_ROL, rolesConAcceso, SECCIONES } from '../navegacion'
import { rutas } from '../router'

vi.mock('../../api/auth', () => ({
  login: vi.fn(),
  logout: vi.fn(),
  refresh: vi.fn(),
  me: vi.fn(),
}))
vi.mock('../../api/client', () => ({ onSesionExpirada: () => () => {} }))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(authApi)

const COMERCIO = { id: 5, nombre_fantasia: 'Almacén Prueba', zona: { id: 1, nombre: 'Zona Norte' } }

function renderComo(rol: Rol, ruta: string) {
  api.refresh.mockResolvedValue('access')
  api.me.mockResolvedValue({
    id: 1,
    email: 'ana@example.com',
    nombre: 'Ana Pérez',
    rol,
    comercio: rol === 'CLIENTE' ? COMERCIO : null,
  })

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

/** Menú de escritorio (siempre en el DOM; en celular lo oculta el CSS). */
async function menuEscritorio() {
  const menus = await screen.findAllByRole('navigation', { name: 'Menú principal' })
  return menus.find((nav) => nav.id !== 'menu-movil')!
}

function etiquetas(nav: HTMLElement) {
  return within(nav)
    .getAllByRole('link')
    .map((link) => link.textContent)
}

beforeEach(() => {
  vi.clearAllMocks()
})

describe('configuracion de navegacion', () => {
  it('el inicio de cada rol es el primer item de su menu', () => {
    expect(inicioPorRol('ADMIN')).toBe('/panel')
    expect(inicioPorRol('OPERADOR')).toBe('/panel')
    expect(inicioPorRol('CLIENTE')).toBe('/catalogo')
  })

  it('el acceso a cada seccion sale del menu', () => {
    expect(rolesConAcceso('usuarios')).toEqual(['ADMIN'])
    expect(rolesConAcceso('productos')).toEqual(['ADMIN', 'OPERADOR'])
    expect(rolesConAcceso('catalogo')).toEqual(['ADMIN', 'OPERADOR', 'CLIENTE'])
    expect(rolesConAcceso('misPedidos')).toEqual(['CLIENTE'])
    expect(rolesConAcceso('carrito')).toEqual(['CLIENTE'])
  })
})

describe('menu por rol', () => {
  it.each([
    [
      'ADMIN',
      [
        'Panel',
        'Pedidos',
        'Catálogo',
        'Clientes',
        'Zonas',
        'Productos',
        'Listas de precios',
        'Usuarios',
      ],
    ],
    ['OPERADOR', ['Panel', 'Pedidos', 'Catálogo', 'Clientes', 'Productos']],
    ['CLIENTE', ['Catálogo', 'Carrito', 'Mis pedidos']],
  ] as const)('%s ve solo sus items', async (rol, esperados) => {
    renderComo(rol, inicioPorRol(rol))

    expect(etiquetas(await menuEscritorio())).toEqual(esperados)
  })

  it('el encabezado muestra nombre, rol y cerrar sesion', async () => {
    renderComo('OPERADOR', '/panel')

    const encabezado = await screen.findByRole('banner')
    expect(within(encabezado).getByText('Ana Pérez')).toBeInTheDocument()
    expect(within(encabezado).getByText('Operador')).toBeInTheDocument()
    expect(within(encabezado).getByRole('button', { name: 'Cerrar sesión' })).toBeInTheDocument()
  })

  it('el encabezado muestra el logo: solo el ícono en celular y completo desde sm', async () => {
    renderComo('OPERADOR', '/panel')

    const encabezado = await screen.findByRole('banner')
    const [icono, completo] = within(encabezado).getAllByRole('img', { name: 'Preventa' })
    expect(icono).toHaveClass('sm:hidden')
    expect(completo).toHaveClass('hidden', 'sm:block')
  })

  it('a un Cliente le muestra el nombre de su comercio en el encabezado', async () => {
    renderComo('CLIENTE', '/catalogo')

    const encabezado = await screen.findByRole('banner')
    expect(within(encabezado).getByText('Cliente · Almacén Prueba')).toBeInTheDocument()
  })

  it('a un Cliente le muestra el carrito con la cantidad de productos', async () => {
    const linea = { codigo: 'C', nombre: 'P', presentacion: 'B', precio: '10.00', cantidad: 4 }
    guardarCarrito(1, [
      { ...linea, producto: 1 },
      { ...linea, producto: 2 },
    ])
    renderComo('CLIENTE', '/catalogo')

    const encabezado = await screen.findByRole('banner')
    expect(within(encabezado).getByRole('link', { name: 'Carrito: 2 productos' })).toHaveAttribute(
      'href',
      '/carrito',
    )
    localStorage.clear()
  })

  it('el carrito vacío se anuncia como vacío', async () => {
    renderComo('CLIENTE', '/catalogo')

    const encabezado = await screen.findByRole('banner')
    expect(within(encabezado).getByRole('link', { name: 'Carrito vacío' })).toBeInTheDocument()
  })

  it('a Administrador y Operador no les muestra comercio', async () => {
    renderComo('OPERADOR', '/panel')

    const encabezado = await screen.findByRole('banner')
    expect(within(encabezado).getByText('Operador')).toBeInTheDocument()
    expect(within(encabezado).queryByText(/·/)).not.toBeInTheDocument()
    expect(within(encabezado).queryByRole('link', { name: /Carrito/ })).not.toBeInTheDocument()
  })

  it('marca el item activo', async () => {
    renderComo('ADMIN', '/zonas')

    const nav = await menuEscritorio()
    expect(within(nav).getByRole('link', { name: 'Zonas' })).toHaveAttribute('aria-current', 'page')
    expect(within(nav).getByRole('link', { name: 'Panel' })).not.toHaveAttribute('aria-current')
  })

  it('el item activo va en el marino de la marca y todos tienen foco visible', async () => {
    renderComo('ADMIN', '/zonas')

    const nav = await menuEscritorio()
    const activo = within(nav).getByRole('link', { name: 'Zonas' })
    const otro = within(nav).getByRole('link', { name: 'Panel' })
    expect(activo).toHaveClass('bg-marca-marino', 'text-white')
    expect(otro).not.toHaveClass('bg-marca-marino')
    for (const item of [activo, otro]) {
      expect(item).toHaveClass('focus-visible:ring-2', 'focus-visible:ring-offset-2')
    }
  })

  it('en escritorio el menu queda fijo debajo del encabezado y scrollea solo (issue #152)', async () => {
    // jsdom no calcula el layout: se verifican las clases. El scroll real se probó en Chrome.
    renderComo('ADMIN', '/zonas')

    const nav = await menuEscritorio()
    const encabezado = screen.getByRole('banner')
    // El encabezado tiene alto fijo en escritorio y el menú usa el mismo valor para ubicarse.
    expect(encabezado).toHaveClass('sticky', 'top-0', 'md:h-encabezado')
    expect(nav).toHaveClass(
      'md:sticky',
      'md:top-encabezado',
      'md:h-[calc(100dvh-var(--spacing-encabezado))]',
      'md:overflow-y-auto',
    )
    // En celular sigue oculto: ahí se usa el menú desplegable.
    expect(nav).toHaveClass('hidden', 'md:block')
    expect(nav).not.toHaveClass('sticky')
  })

  it('navegar desde el menu cambia de pagina y de item activo', async () => {
    const router = renderComo('ADMIN', '/panel')
    const user = userEvent.setup()

    await user.click(within(await menuEscritorio()).getByRole('link', { name: 'Usuarios' }))

    expect(await screen.findByRole('heading', { name: 'Usuarios' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/usuarios')
    expect(within(await menuEscritorio()).getByRole('link', { name: 'Usuarios' })).toHaveAttribute(
      'aria-current',
      'page',
    )
  })
})

describe('proteccion de rutas por rol', () => {
  it.each([
    ['OPERADOR', '/usuarios', '/panel'],
    ['OPERADOR', '/zonas', '/panel'],
    ['OPERADOR', '/mis-pedidos', '/panel'],
    ['CLIENTE', '/panel', '/catalogo'],
    ['CLIENTE', '/listas-precios', '/catalogo'],
    ['ADMIN', '/mis-pedidos', '/panel'],
    ['OPERADOR', '/mis-pedidos/5', '/panel'],
    ['ADMIN', '/carrito/confirmado/5', '/panel'],
    ['CLIENTE', '/pedidos/nuevo', '/catalogo'],
    ['CLIENTE', '/pedidos/5', '/catalogo'],
    ['CLIENTE', '/pedidos/nuevo/confirmado/5', '/catalogo'],
  ] as const)('%s que entra a %s va a %s', async (rol, ruta, inicio) => {
    const router = renderComo(rol, ruta)

    await menuEscritorio()
    await vi.waitFor(() => expect(router.state.location.pathname).toBe(inicio))
  })

  it('cada seccion de cada menu es accesible para ese rol', async () => {
    for (const rol of Object.keys(MENU_POR_ROL) as Rol[]) {
      for (const id of MENU_POR_ROL[rol]) {
        expect(rolesConAcceso(id)).toContain(rol)
      }
    }
  })

  it('Productos tiene su pantalla (ya no es un placeholder)', async () => {
    renderComo('ADMIN', SECCIONES.productos.ruta)

    // La pantalla se carga diferida: primero el aviso de carga, después la pantalla real.
    expect(await screen.findByRole('heading', { level: 1, name: 'Productos' })).toBeInTheDocument()
    expect(screen.queryByText(/próximamente/i)).not.toBeInTheDocument()
  })

  it.each<Rol>(['ADMIN', 'OPERADOR'])(
    '%s: Pedidos tiene "Nuevo pedido", que abre la carga con el menú en Pedidos',
    async (rol) => {
      const router = renderComo(rol, SECCIONES.pedidos.ruta)
      const user = userEvent.setup()

      expect(await screen.findByRole('heading', { name: 'Pedidos' })).toBeInTheDocument()
      await user.click(screen.getByRole('link', { name: /Nuevo pedido/ }))

      expect(router.state.location.pathname).toBe('/pedidos/nuevo')
      expect(await screen.findByRole('heading', { name: 'Nuevo pedido' })).toBeInTheDocument()
      expect(within(await menuEscritorio()).getByRole('link', { name: 'Pedidos' })).toHaveAttribute(
        'aria-current',
        'page',
      )
    },
  )
})

describe('menu en celular', () => {
  async function botonMenu() {
    return screen.findByRole('button', { name: /menú/ })
  }

  it('abre y cierra con el boton, con aria-expanded', async () => {
    renderComo('CLIENTE', '/catalogo')
    const user = userEvent.setup()
    const boton = await botonMenu()

    expect(boton).toHaveAttribute('aria-expanded', 'false')
    expect(boton).toHaveAccessibleName('Abrir menú')
    expect(document.getElementById('menu-movil')).toBeNull()

    await user.click(boton)

    expect(boton).toHaveAttribute('aria-expanded', 'true')
    expect(boton).toHaveAccessibleName('Cerrar menú')
    const menu = document.getElementById(boton.getAttribute('aria-controls')!)!
    expect(etiquetas(menu)).toEqual(['Catálogo', 'Carrito', 'Mis pedidos'])

    await user.click(boton)

    expect(boton).toHaveAttribute('aria-expanded', 'false')
    expect(document.getElementById('menu-movil')).toBeNull()
  })

  it('se maneja con teclado y Escape lo cierra devolviendo el foco al boton', async () => {
    renderComo('CLIENTE', '/catalogo')
    const user = userEvent.setup()
    const boton = await botonMenu()

    boton.focus()
    await user.keyboard('{Enter}')
    expect(boton).toHaveAttribute('aria-expanded', 'true')

    await user.tab()
    expect(
      within(document.getElementById('menu-movil')!).getByRole('link', { name: 'Catálogo' }),
    ).toHaveFocus()

    await user.keyboard('{Escape}')
    expect(boton).toHaveAttribute('aria-expanded', 'false')
    expect(boton).toHaveFocus()
  })

  it('elegir un item navega y cierra el menu', async () => {
    const router = renderComo('CLIENTE', '/catalogo')
    const user = userEvent.setup()
    const boton = await botonMenu()

    await user.click(boton)
    const menu = document.getElementById('menu-movil')!
    await user.click(within(menu).getByRole('link', { name: 'Mis pedidos' }))

    expect(await screen.findByRole('heading', { name: 'Mis pedidos' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/mis-pedidos')
    expect(boton).toHaveAttribute('aria-expanded', 'false')
    expect(document.getElementById('menu-movil')).toBeNull()
  })
})
