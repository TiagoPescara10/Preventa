import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as catalogoApi from '../../../api/catalogo'
import { crearQueryClient } from '../../../lib/queryClient'
import { esperarSinViolaciones } from '../../../test/axe'
import type { Paginado } from '../../../types/api'
import type { ItemCatalogo, ListaDelCatalogo } from '../../../types/catalogo'
import type { Rol } from '../../../types/usuario'
import { AuthContext, type AuthContextValue } from '../../auth/AuthContext'
import { leerCarrito } from '../../carrito/almacenamiento'
import { CarritoProvider } from '../../carrito/CarritoProvider'
import { CatalogoPage } from '../CatalogoPage'

vi.mock('../../../api/catalogo', () => ({
  listarCatalogo: vi.fn(),
  listarCategoriasCatalogo: vi.fn(),
  listarListasCatalogo: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(catalogoApi)

const ALMACEN = { id: 1, nombre: 'Almacén' }
const BEBIDAS = { id: 2, nombre: 'Bebidas' }

function item(id: number, nombre: string, extra: Partial<ItemCatalogo> = {}): ItemCatalogo {
  return {
    id,
    codigo: `P-${id}`,
    nombre,
    presentacion: 'Bulto x10',
    categoria: ALMACEN,
    precio: '38500.00',
    hay_stock: true,
    ...extra,
  }
}

const YERBA = item(1, 'Yerba 1kg')
const ACEITE = item(2, 'Aceite 900ml', { precio: '1250000.50', hay_stock: false })
const AGUA = item(3, 'Agua 2L', { categoria: BEBIDAS, precio: '900.00' })

function pagina(results: ItemCatalogo[], extra: Partial<Paginado<ItemCatalogo>> = {}) {
  return { count: results.length, next: null, previous: null, results, ...extra }
}

const GENERAL: ListaDelCatalogo = { id: 1, nombre: 'General', activo: true }
const MAYORISTA: ListaDelCatalogo = { id: 2, nombre: 'Mayorista', activo: true }
const VIEJA: ListaDelCatalogo = { id: 3, nombre: 'Vieja', activo: false }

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

function renderPagina(rol: Rol = 'CLIENTE', ruta = '/catalogo') {
  const auth: AuthContextValue = {
    usuario: {
      id: 1,
      email: 'rosa@example.com',
      nombre: 'Rosa',
      rol,
      comercio:
        rol === 'CLIENTE'
          ? { id: 7, nombre_fantasia: 'Almacén Doña Rosa', zona: { id: 1, nombre: 'Norte' } }
          : null,
    },
    cargando: false,
    motivoSinSesion: 'sin-sesion',
    login: vi.fn(),
    logout: vi.fn(),
    actualizarUsuario: vi.fn(),
  }
  const router = createMemoryRouter(
    [
      { path: '/catalogo', element: <CatalogoPage /> },
      { path: '/listas-precios', element: <p>Pantalla de listas</p> },
    ],
    { initialEntries: [ruta] },
  )
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <AuthContext value={auth}>
        <CarritoProvider>
          <RouterProvider router={router} />
        </CarritoProvider>
      </AuthContext>
    </QueryClientProvider>,
  )
  return { user: userEvent.setup(), router }
}

async function grilla() {
  return screen.findByRole('list', { name: 'Productos' })
}

function tarjeta(nombre: string) {
  return screen.getByRole('article', { name: nombre })
}

function ultimaLlamada() {
  return api.listarCatalogo.mock.calls.at(-1)![0]
}

beforeEach(() => {
  vi.clearAllMocks()
  api.listarCatalogo.mockResolvedValue(pagina([YERBA, ACEITE, AGUA]))
  api.listarCategoriasCatalogo.mockResolvedValue([ALMACEN, BEBIDAS])
  api.listarListasCatalogo.mockResolvedValue([GENERAL, MAYORISTA, VIEJA])
})

// =================================================================================

describe('CLIENTE', () => {
  it('ve el nombre de su comercio y los productos de su lista, sin elegir lista', async () => {
    renderPagina('CLIENTE')
    await grilla()

    expect(screen.getByText(/Precios para/)).toHaveTextContent('Precios para Almacén Doña Rosa')
    expect(screen.queryByLabelText('Lista de precios')).not.toBeInTheDocument()
    expect(api.listarListasCatalogo).not.toHaveBeenCalled()
    expect(api.listarCatalogo).toHaveBeenCalledWith({ page: 1 })
    expect(screen.getByText('3 productos')).toBeInTheDocument()
  })

  it('cada tarjeta muestra nombre, presentación, categoría, precio argentino y disponibilidad', async () => {
    renderPagina('CLIENTE')
    await grilla()

    const yerba = tarjeta('Yerba 1kg')
    expect(yerba).toHaveTextContent('Almacén')
    expect(yerba).toHaveTextContent('Bulto x10')
    expect(yerba).toHaveTextContent(/\$\s38\.500,00/)
    expect(within(yerba).getByText('Disponible')).toBeInTheDocument()

    const aceite = tarjeta('Aceite 900ml')
    expect(aceite).toHaveTextContent(/\$\s1\.250\.000,50/)
    expect(within(aceite).getByText('Sin stock')).toBeInTheDocument()
    // El cliente no ve cantidades.
    expect(screen.queryByText(/bultos?$/)).not.toBeInTheDocument()
  })

  it('el 403 de RN-09 se muestra como pantalla, no como toast', async () => {
    const detalle =
      'Tu comercio Almacén Doña Rosa está inactivo: no podés ver el catálogo ni hacer pedidos. Comunicate con la distribuidora.'
    api.listarCatalogo.mockRejectedValue(errorHttp(403, { codigo: 'RN-09', detalle }))
    api.listarCategoriasCatalogo.mockRejectedValue(errorHttp(403, { codigo: 'RN-09', detalle }))
    renderPagina('CLIENTE')

    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('No podés ver el catálogo')
    expect(alerta).toHaveTextContent(detalle)
    expect(screen.queryByRole('search')).not.toBeInTheDocument()
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('lista sin productos: mensaje para el cliente', async () => {
    api.listarCatalogo.mockResolvedValue(pagina([]))
    renderPagina('CLIENTE')

    expect(
      await screen.findByText(/Todavía no hay productos disponibles en tu lista de precios/),
    ).toBeInTheDocument()
  })
})

describe('carrito (CLIENTE)', () => {
  afterEach(() => localStorage.clear())

  it('"Agregar" suma bultos al carrito y muestra cuántos hay', async () => {
    const { user } = renderPagina('CLIENTE')
    await grilla()
    const yerba = tarjeta('Yerba 1kg')
    const boton = within(yerba).getByRole('button', { name: 'Agregar Yerba 1kg al carrito' })

    await user.click(boton)
    await user.click(boton)

    expect(within(yerba).getByText('En el carrito: 2')).toBeInTheDocument()
    expect(leerCarrito(1)).toEqual([
      {
        producto: 1,
        codigo: 'P-1',
        nombre: 'Yerba 1kg',
        presentacion: 'Bulto x10',
        precio: '38500.00',
        cantidad: 2,
      },
    ])
  })

  it('sin stock el botón está deshabilitado', async () => {
    renderPagina('CLIENTE')
    await grilla()

    expect(
      within(tarjeta('Aceite 900ml')).getByRole('button', { name: /Agregar Aceite/ }),
    ).toBeDisabled()
  })

  it.each<Rol>(['ADMIN', 'OPERADOR'])('%s no tiene botón Agregar', async (rol) => {
    renderPagina(rol)
    await grilla()

    expect(screen.queryByRole('button', { name: /al carrito/ })).not.toBeInTheDocument()
  })
})

describe('búsqueda y filtros', () => {
  it('busca con debounce', async () => {
    const { user } = renderPagina('CLIENTE')
    await grilla()
    api.listarCatalogo.mockClear()

    await user.type(screen.getByLabelText('Buscar producto'), 'yer')

    await waitFor(() => expect(api.listarCatalogo).toHaveBeenCalledTimes(1))
    expect(ultimaLlamada()).toEqual({ search: 'yer', page: 1 })
  })

  it('filtra por categoría con chips y por "Solo con stock"', async () => {
    const { user } = renderPagina('CLIENTE')
    await grilla()

    const chips = await screen.findByRole('group', { name: 'Categorías' })
    expect(
      within(chips)
        .getAllByRole('button')
        .map((b) => b.textContent),
    ).toEqual(['Todas', 'Almacén', 'Bebidas'])
    expect(within(chips).getByRole('button', { name: 'Todas' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )

    await user.click(within(chips).getByRole('button', { name: 'Bebidas' }))
    expect(within(chips).getByRole('button', { name: 'Bebidas' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    await waitFor(() => expect(ultimaLlamada()).toEqual({ categoria: 2, page: 1 }))

    await user.click(screen.getByLabelText('Solo con stock'))
    await waitFor(() => expect(ultimaLlamada()).toEqual({ categoria: 2, con_stock: true, page: 1 }))
  })

  it('sin resultados: lo dice y permite limpiar los filtros', async () => {
    const { user } = renderPagina('CLIENTE')
    await grilla()
    api.listarCatalogo.mockResolvedValue(pagina([]))

    await user.type(screen.getByLabelText('Buscar producto'), 'xyz')

    expect(await screen.findByText('No encontramos productos')).toBeInTheDocument()
    expect(screen.getByText('Nada coincide con «xyz» con los filtros elegidos.')).toBeVisible()

    api.listarCatalogo.mockResolvedValue(pagina([YERBA]))
    await user.click(screen.getByRole('button', { name: 'Limpiar filtros' }))

    expect(screen.getByLabelText('Buscar producto')).toHaveValue('')
    expect(await screen.findByRole('article', { name: 'Yerba 1kg' })).toBeInTheDocument()
  })
})

describe('"Cargar más"', () => {
  it('suma la página siguiente a las anteriores', async () => {
    const primeras = Array.from({ length: 20 }, (_, i) => item(i + 1, `Producto ${i + 1}`))
    api.listarCatalogo.mockImplementation(async ({ page } = {}) =>
      page === 2
        ? pagina([item(21, 'Producto 21')], { count: 21, previous: 'x' })
        : pagina(primeras, { count: 21, next: 'http://x/?page=2' }),
    )
    const { user } = renderPagina('CLIENTE')
    await grilla()

    expect(screen.getByText('Mostrando 20 de 21')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Cargar más productos' }))

    expect(await screen.findByRole('article', { name: 'Producto 21' })).toBeInTheDocument()
    expect(within(await grilla()).getAllByRole('article')).toHaveLength(21)
    expect(ultimaLlamada()).toEqual({ page: 2 })
    expect(screen.queryByRole('button', { name: 'Cargar más productos' })).not.toBeInTheDocument()
  })
})

// =================================================================================

describe('ADMIN y OPERADOR', () => {
  it.each<Rol>(['ADMIN', 'OPERADOR'])(
    '%s elige la lista arriba; arranca con la primera activa y ve la cantidad',
    async (rol) => {
      api.listarCatalogo.mockResolvedValue(
        pagina([
          { ...YERBA, stock_disponible: 12 },
          { ...ACEITE, stock_disponible: 0 },
        ]),
      )
      const { router } = renderPagina(rol)
      await grilla()

      const select = screen.getByLabelText('Lista de precios')
      expect(select).toHaveValue('1')
      expect(
        within(select)
          .getAllByRole('option')
          .map((o) => o.textContent),
      ).toEqual(['General', 'Mayorista', 'Vieja (inactiva)'])
      expect(router.state.location.search).toBe('?lista=1')
      expect(api.listarCatalogo).toHaveBeenCalledWith({ lista: 1, page: 1 })
      expect(api.listarCategoriasCatalogo).toHaveBeenCalledWith(1)
      expect(within(tarjeta('Yerba 1kg')).getByText('Disponible · 12 bultos')).toBeInTheDocument()
      expect(within(tarjeta('Aceite 900ml')).getByText('Sin stock')).toBeInTheDocument()
      expect(screen.queryByText(/Precios para/)).not.toBeInTheDocument()
    },
  )

  it('respeta la lista de la URL y al cambiarla vuelve los filtros a cero', async () => {
    const { user, router } = renderPagina('OPERADOR', '/catalogo?lista=2')
    await grilla()
    expect(screen.getByLabelText('Lista de precios')).toHaveValue('2')

    await user.type(screen.getByLabelText('Buscar producto'), 'yer')
    await waitFor(() => expect(ultimaLlamada()).toEqual({ lista: 2, search: 'yer', page: 1 }))

    await user.selectOptions(screen.getByLabelText('Lista de precios'), '3')

    await waitFor(() => expect(ultimaLlamada()).toEqual({ lista: 3, page: 1 }))
    expect(router.state.location.search).toBe('?lista=3')
    expect(screen.getByLabelText('Buscar producto')).toHaveValue('')
  })

  it('ADMIN: lista sin productos ofrece cargar precios', async () => {
    api.listarCatalogo.mockResolvedValue(pagina([]))
    const { user } = renderPagina('ADMIN')

    expect(
      await screen.findByText('La lista General todavía no tiene productos con precio.'),
    ).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Cargar precios en General' }))
    expect(await screen.findByText('Pantalla de listas')).toBeInTheDocument()
  })

  it('OPERADOR: lista sin productos no ofrece cargar precios', async () => {
    api.listarCatalogo.mockResolvedValue(pagina([]))
    renderPagina('OPERADOR')

    await screen.findByText('La lista General todavía no tiene productos con precio.')
    expect(screen.queryByRole('link')).not.toBeInTheDocument()
  })

  it('sin listas lo dice', async () => {
    api.listarListasCatalogo.mockResolvedValue([])
    renderPagina('ADMIN')

    expect(await screen.findByText(/Todavía no hay listas de precios/)).toBeInTheDocument()
    expect(api.listarCatalogo).not.toHaveBeenCalled()
  })
})

describe('accesibilidad del catálogo (axe-core)', () => {
  afterEach(() => localStorage.clear())

  it('CLIENTE: grilla, con productos en el carrito y sin resultados', async () => {
    const { user } = renderPagina('CLIENTE')
    await grilla()
    await esperarSinViolaciones()

    await user.click(screen.getByRole('button', { name: 'Agregar Yerba 1kg al carrito' }))
    await esperarSinViolaciones()

    api.listarCatalogo.mockResolvedValue(pagina([]))
    await user.type(screen.getByRole('searchbox'), 'zzz')
    await screen.findByText(/No hay productos|No encontramos/)
    await esperarSinViolaciones()
  })

  it('ADMIN: con el selector de lista', async () => {
    renderPagina('ADMIN')
    await grilla()
    await esperarSinViolaciones()
  })
})
