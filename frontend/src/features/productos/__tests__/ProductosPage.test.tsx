import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as categoriasApi from '../../../api/categorias'
import * as productosApi from '../../../api/productos'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Paginado } from '../../../types/api'
import type { Categoria, Producto } from '../../../types/catalogo'
import type { Rol } from '../../../types/usuario'
import { AuthContext, type AuthContextValue } from '../../auth/AuthContext'
import { ProductosPage } from '../ProductosPage'

vi.mock('../../../api/productos', () => ({
  listarProductos: vi.fn(),
  crearProducto: vi.fn(),
  editarProducto: vi.fn(),
  actualizarStock: vi.fn(),
  activarProducto: vi.fn(),
  desactivarProducto: vi.fn(),
}))
vi.mock('../../../api/categorias', () => ({
  listarCategorias: vi.fn(),
  crearCategoria: vi.fn(),
  editarCategoria: vi.fn(),
  activarCategoria: vi.fn(),
  desactivarCategoria: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(productosApi)
const catApi = vi.mocked(categoriasApi)

function categoria(id: number, nombre: string, activo = true): Categoria {
  return {
    id,
    nombre,
    activo,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
  }
}

const ALMACEN = categoria(1, 'Almacén')
const LIMPIEZA = categoria(2, 'Limpieza')
const BEBIDAS = categoria(3, 'Bebidas', false)

function producto(id: number, datos: Partial<Producto> = {}): Producto {
  return {
    id,
    codigo: `P-${id}`,
    nombre: `Producto ${id}`,
    presentacion: 'Bulto x10',
    categoria: { id: ALMACEN.id, nombre: ALMACEN.nombre },
    stock_disponible: 50,
    activo: true,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
    ...datos,
  }
}

const GALLETITAS = producto(1, {
  codigo: 'GAL-001',
  nombre: 'Galletitas de agua',
  presentacion: 'Bulto x20',
  stock_disponible: 1250,
})
const AGUA = producto(2, {
  codigo: 'AGU-002',
  nombre: 'Agua 2L',
  presentacion: 'Pack x6',
  categoria: { id: BEBIDAS.id, nombre: BEBIDAS.nombre },
  stock_disponible: 0,
  activo: false,
})

function pagina(results: Producto[], extra: Partial<Paginado<Producto>> = {}) {
  return { count: results.length, next: null, previous: null, results, ...extra }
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

function renderPagina(rol: Rol = 'ADMIN') {
  const auth: AuthContextValue = {
    usuario: { id: 1, email: 'ana@example.com', nombre: 'Ana', rol, comercio: null },
    cargando: false,
    motivoSinSesion: 'sin-sesion',
    login: vi.fn(),
    logout: vi.fn(),
    actualizarUsuario: vi.fn(),
  }
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <AuthContext value={auth}>
        <ProductosPage />
      </AuthContext>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

async function tabla(nombre = 'Productos') {
  return screen.findByRole('table', { name: nombre })
}

function filaDe(t: HTMLElement, texto: string) {
  return within(t).getByText(texto).closest('tr')!
}

function ultimaLlamada() {
  return api.listarProductos.mock.calls.at(-1)![0]
}

function dialogo() {
  return screen.getByRole('dialog')
}

beforeEach(() => {
  vi.clearAllMocks()
  api.listarProductos.mockResolvedValue(pagina([GALLETITAS, AGUA]))
  catApi.listarCategorias.mockImplementation(async ({ activo } = {}) =>
    [ALMACEN, BEBIDAS, LIMPIEZA].filter((c) => activo === undefined || c.activo === activo),
  )
})

describe('pestañas', () => {
  it('ADMIN ve las pestañas Productos y Categorías', async () => {
    const user = renderPagina()

    const lista = screen.getByRole('tablist', { name: 'Productos y categorías' })
    const tabs = within(lista).getAllByRole('tab')
    expect(tabs.map((t) => t.textContent)).toEqual(['Productos', 'Categorías'])
    expect(tabs[0]).toHaveAttribute('aria-selected', 'true')
    expect(await tabla()).toBeInTheDocument()

    await user.click(tabs[1])

    expect(await tabla('Categorías')).toBeInTheDocument()
    expect(screen.getByRole('tabpanel', { name: 'Categorías' })).toBeInTheDocument()
  })

  it('OPERADOR no tiene pestañas ni categorías: solo productos', async () => {
    renderPagina('OPERADOR')

    expect(await tabla()).toBeInTheDocument()
    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
    expect(screen.queryByRole('tab', { name: 'Categorías' })).not.toBeInTheDocument()
  })
})

describe('listado de productos', () => {
  it('muestra código, nombre, presentación, categoría, stock y estado', async () => {
    renderPagina()
    const t = await tabla()

    expect(
      within(t)
        .getAllByRole('columnheader')
        .map((th) => th.textContent),
    ).toEqual(['Código', 'Nombre', 'Presentación', 'Categoría', 'Stock', 'Estado', 'Acciones'])
    const celdas = within(filaDe(t, 'Galletitas de agua'))
      .getAllByRole('cell')
      .map((c) => c.textContent)
    expect(celdas.slice(0, 6)).toEqual([
      'GAL-001',
      'Galletitas de agua',
      'Bulto x20',
      'Almacén',
      '1250'.replace(/(\d)(\d{3})$/, '$1.$2'),
      'Activo',
    ])
  })

  it('marca el stock 0 como "Sin stock"', async () => {
    renderPagina()
    const t = await tabla()

    const agua = filaDe(t, 'Agua 2L')
    expect(within(agua).getByText('Sin stock')).toBeInTheDocument()
    expect(within(agua).getByText('Inactivo')).toBeInTheDocument()
  })

  it('en celular muestra los mismos productos como tarjetas', async () => {
    renderPagina()
    const lista = await screen.findByRole('list', { name: 'Productos' })

    const tarjetas = within(lista).getAllByRole('listitem')
    expect(tarjetas).toHaveLength(2)
    expect(tarjetas[1]).toHaveTextContent('Agua 2L')
    expect(tarjetas[1]).toHaveTextContent('CódigoAGU-002')
    expect(tarjetas[1]).toHaveTextContent('StockSin stock')
    expect(
      within(tarjetas[1]).getByRole('button', { name: 'Actualizar stock de Agua 2L' }),
    ).toBeVisible()
  })

  it('busca por nombre o código con debounce (una sola consulta)', async () => {
    const user = renderPagina()
    await tabla()
    api.listarProductos.mockClear()

    await user.type(screen.getByLabelText('Buscar'), 'GAL-0')

    await waitFor(() => expect(api.listarProductos).toHaveBeenCalledTimes(1))
    expect(ultimaLlamada()).toEqual({
      search: 'GAL-0',
      categoria: undefined,
      activo: undefined,
      page: 1,
    })
  })

  it('filtra por categoría (incluye las inactivas) y por estado', async () => {
    const user = renderPagina()
    await tabla()

    const select = screen.getByLabelText('Categoría')
    await within(select).findByRole('option', { name: 'Bebidas (inactiva)' })
    await user.selectOptions(select, '2')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ categoria: 2 }))
    await user.selectOptions(screen.getByLabelText('Estado'), 'activos')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ categoria: 2, activo: true }))
  })

  it('pagina y un filtro nuevo vuelve a la primera página', async () => {
    api.listarProductos.mockResolvedValue(
      pagina([GALLETITAS, AGUA], { count: 45, next: 'http://x/?page=2' }),
    )
    const user = renderPagina()
    await tabla()

    expect(screen.getByText('1–20 de 45 · Página 1 de 3')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Siguiente' }))
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ page: 2 }))

    await user.selectOptions(screen.getByLabelText('Estado'), 'inactivos')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ page: 1, activo: false }))
  })

  it.each([
    [false, 'Todavía no hay productos cargados.'],
    [true, 'No hay productos que coincidan con la búsqueda.'],
  ])('lista vacía (con filtros: %s)', async (conFiltro, texto) => {
    api.listarProductos.mockResolvedValue(pagina([]))
    const user = renderPagina()
    if (conFiltro) await user.selectOptions(screen.getByLabelText('Estado'), 'inactivos')

    expect(await screen.findByText(texto)).toBeInTheDocument()
  })

  it('si falla la carga muestra el error y permite reintentar', async () => {
    api.listarProductos.mockRejectedValueOnce(errorHttp(403))
    const user = renderPagina()

    const alerta = await screen.findByRole('alert')
    await user.click(within(alerta).getByRole('button', { name: 'Reintentar' }))

    expect(await tabla()).toBeInTheDocument()
  })
})

describe('OPERADOR', () => {
  it('solo tiene "Actualizar stock": sin alta, edición ni activación', async () => {
    renderPagina('OPERADOR')
    const t = await tabla()

    expect(screen.queryByRole('button', { name: 'Nuevo producto' })).not.toBeInTheDocument()
    const fila = filaDe(t, 'Galletitas de agua')
    expect(
      within(fila)
        .getAllByRole('button')
        .map((b) => b.textContent),
    ).toEqual(['Actualizar stock'])
  })

  it('actualiza el stock', async () => {
    api.actualizarStock.mockResolvedValue({ ...GALLETITAS, stock_disponible: 12 })
    const user = renderPagina('OPERADOR')
    const t = await tabla()

    await user.click(
      within(t).getByRole('button', { name: 'Actualizar stock de Galletitas de agua' }),
    )
    const campo = within(dialogo()).getByLabelText('Stock disponible (bultos)')
    expect(campo).toHaveValue('1250')
    await user.clear(campo)
    await user.type(campo, '12')
    await user.click(within(dialogo()).getByRole('button', { name: 'Guardar stock' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.actualizarStock).toHaveBeenCalledWith(1, 12)
    expect(toast.success).toHaveBeenCalledWith(
      'Stock de Galletitas de agua actualizado: 12.',
      expect.anything(),
    )
  })
})

describe('actualizar stock', () => {
  async function abrirStock(user: ReturnType<typeof userEvent.setup>) {
    const t = await tabla()
    await user.click(within(t).getByRole('button', { name: 'Actualizar stock de Agua 2L' }))
    return within(dialogo()).getByLabelText('Stock disponible (bultos)')
  }

  it.each([
    ['', 'Ingresá el stock'],
    ['-3', 'El stock no puede ser negativo'],
    ['2.5', 'El stock tiene que ser un número entero'],
  ])('valida %j antes de enviar', async (valor, mensaje) => {
    const user = renderPagina()
    const campo = await abrirStock(user)

    await user.clear(campo)
    if (valor) await user.type(campo, valor)
    await user.click(within(dialogo()).getByRole('button', { name: 'Guardar stock' }))

    expect(await within(dialogo()).findByText(mensaje)).toBeInTheDocument()
    expect(campo).toHaveAttribute('aria-invalid', 'true')
    expect(api.actualizarStock).not.toHaveBeenCalled()
  })

  it('acepta 0', async () => {
    api.actualizarStock.mockResolvedValue({ ...AGUA, stock_disponible: 0 })
    const user = renderPagina()
    await abrirStock(user)

    await user.click(within(dialogo()).getByRole('button', { name: 'Guardar stock' }))

    await waitFor(() => expect(api.actualizarStock).toHaveBeenCalledWith(2, 0))
  })

  it('muestra el error del backend debajo del campo', async () => {
    api.actualizarStock.mockRejectedValue(
      errorHttp(400, { stock_disponible: ['El stock es demasiado grande.'] }),
    )
    const user = renderPagina()
    const campo = await abrirStock(user)

    await user.type(campo, '9')
    await user.click(within(dialogo()).getByRole('button', { name: 'Guardar stock' }))

    expect(await within(dialogo()).findByText('El stock es demasiado grande.')).toBeInTheDocument()
    expect(screen.getByRole('dialog')).toBeInTheDocument()
  })
})

describe('alta de producto', () => {
  async function abrirAlta(user: ReturnType<typeof userEvent.setup>) {
    await tabla()
    await user.click(screen.getByRole('button', { name: 'Nuevo producto' }))
    return within(dialogo())
  }

  it('valida con los mismos mensajes que el backend', async () => {
    const user = renderPagina()
    const d = await abrirAlta(user)

    await user.clear(d.getByLabelText('Stock inicial (bultos)'))
    await user.type(d.getByLabelText('Stock inicial (bultos)'), '-1')
    await user.click(d.getByRole('button', { name: 'Crear producto' }))

    expect(await d.findByText('Ingresá el código')).toBeInTheDocument()
    expect(d.getByText('Ingresá el nombre')).toBeInTheDocument()
    expect(d.getByText('Ingresá la presentación')).toBeInTheDocument()
    expect(d.getByLabelText('Categoría')).toHaveAccessibleDescription('Elegí una categoría')
    expect(d.getByText('El stock no puede ser negativo')).toBeInTheDocument()
    expect(api.crearProducto).not.toHaveBeenCalled()
  })

  it('el selector de categoría solo ofrece las activas', async () => {
    const user = renderPagina()
    const d = await abrirAlta(user)

    const select = d.getByLabelText('Categoría')
    await within(select).findByRole('option', { name: 'Almacén' })
    expect(
      within(select)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['Elegí una categoría', 'Almacén', 'Limpieza'])
  })

  it('crea el producto con su stock inicial', async () => {
    api.crearProducto.mockResolvedValue(GALLETITAS)
    const user = renderPagina()
    const d = await abrirAlta(user)

    await user.type(d.getByLabelText('Código'), ' GAL-001 ')
    await user.type(d.getByLabelText('Nombre'), 'Galletitas de agua')
    await user.type(d.getByLabelText('Presentación'), 'Bulto x20')
    const select = d.getByLabelText('Categoría')
    await within(select).findByRole('option', { name: 'Almacén' })
    await user.selectOptions(select, '1')
    expect(d.getByLabelText('Stock inicial (bultos)')).toHaveValue('0')
    await user.clear(d.getByLabelText('Stock inicial (bultos)'))
    await user.type(d.getByLabelText('Stock inicial (bultos)'), '40')
    await user.click(d.getByRole('button', { name: 'Crear producto' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.crearProducto).toHaveBeenCalledWith({
      codigo: 'GAL-001',
      nombre: 'Galletitas de agua',
      presentacion: 'Bulto x20',
      categoria: 1,
      stock_disponible: 40,
    })
    expect(toast.success).toHaveBeenCalledWith(
      'Producto Galletitas de agua creado.',
      expect.anything(),
    )
  })

  it('muestra los 400 del backend debajo de cada campo', async () => {
    api.crearProducto.mockRejectedValue(
      errorHttp(400, {
        codigo: ['Ya existe un producto con este código.'],
        categoria: ['La categoría Almacén está inactiva: elegí una categoría activa.'],
      }),
    )
    const user = renderPagina()
    const d = await abrirAlta(user)

    await user.type(d.getByLabelText('Código'), 'GAL-001')
    await user.type(d.getByLabelText('Nombre'), 'Galletitas')
    await user.type(d.getByLabelText('Presentación'), 'Bulto x20')
    const select = d.getByLabelText('Categoría')
    await within(select).findByRole('option', { name: 'Almacén' })
    await user.selectOptions(select, '1')
    await user.click(d.getByRole('button', { name: 'Crear producto' }))

    expect(await d.findByText('Ya existe un producto con este código.')).toBeInTheDocument()
    expect(
      d.getByText('La categoría Almacén está inactiva: elegí una categoría activa.'),
    ).toBeInTheDocument()
    expect(d.getByLabelText('Código')).toHaveAttribute('aria-invalid', 'true')
  })
})

describe('edición de producto', () => {
  it('no tiene campo de stock y no lo envía', async () => {
    api.editarProducto.mockResolvedValue({ ...GALLETITAS, nombre: 'Galletitas' })
    const user = renderPagina()
    const t = await tabla()

    await user.click(within(t).getByRole('button', { name: 'Editar Galletitas de agua' }))
    const d = within(dialogo())
    expect(d.getByLabelText('Código')).toHaveValue('GAL-001')
    expect(d.queryByLabelText(/Stock/)).not.toBeInTheDocument()
    await waitFor(() => expect(d.getByLabelText('Categoría')).toHaveValue('1'))

    await user.clear(d.getByLabelText('Nombre'))
    await user.type(d.getByLabelText('Nombre'), 'Galletitas')
    await user.click(d.getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(api.editarProducto).toHaveBeenCalled())
    expect(api.editarProducto).toHaveBeenCalledWith(1, {
      codigo: 'GAL-001',
      nombre: 'Galletitas',
      presentacion: 'Bulto x20',
      categoria: 1,
    })
  })

  it('conserva la categoría actual aunque esté inactiva', async () => {
    const user = renderPagina()
    const t = await tabla()

    await user.click(within(t).getByRole('button', { name: 'Editar Agua 2L' }))
    const select = within(dialogo()).getByLabelText('Categoría')

    await waitFor(() => expect(select).toHaveValue('3'))
    expect(within(select).getByRole('option', { name: 'Bebidas (inactiva)' })).toBeInTheDocument()
  })
})

describe('activar y desactivar productos (RN-09)', () => {
  it('desactiva con confirmación', async () => {
    api.desactivarProducto.mockResolvedValue({ ...GALLETITAS, activo: false })
    const user = renderPagina()
    const t = await tabla()

    await user.click(within(t).getByRole('button', { name: 'Desactivar Galletitas de agua' }))
    expect(dialogo()).toHaveTextContent('sale del catálogo')
    await user.click(within(dialogo()).getByRole('button', { name: 'Desactivar' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.desactivarProducto).toHaveBeenCalledWith(1)
    expect(toast.success).toHaveBeenCalledWith(
      'Producto Galletitas de agua desactivado.',
      expect.anything(),
    )
  })

  it('el 409 al activar explica que la categoría está inactiva', async () => {
    const detalle =
      'No se puede activar Agua 2L: su categoría Bebidas está inactiva. Activá la categoría o pasá el producto a otra categoría primero.'
    api.activarProducto.mockRejectedValue(errorHttp(409, { codigo: 'RN-09', detalle }))
    const user = renderPagina()
    const t = await tabla()

    await user.click(within(t).getByRole('button', { name: 'Activar Agua 2L' }))
    expect(dialogo()).toHaveTextContent('Su categoría (Bebidas) tiene que estar activa.')
    await user.click(within(dialogo()).getByRole('button', { name: 'Activar' }))

    expect(await within(dialogo()).findByRole('alert')).toHaveTextContent(detalle)
    expect(within(dialogo()).getByRole('button', { name: 'Cerrar' })).toBeInTheDocument()
  })
})

describe('categorías (ADMIN)', () => {
  async function abrirCategorias(user: ReturnType<typeof userEvent.setup>) {
    await user.click(screen.getByRole('tab', { name: 'Categorías' }))
    return tabla('Categorías')
  }

  it('lista con estado y filtra', async () => {
    const user = renderPagina()
    const t = await abrirCategorias(user)

    expect(within(filaDe(t, 'Almacén')).getByText('Activa')).toBeInTheDocument()
    expect(within(filaDe(t, 'Bebidas')).getByText('Inactiva')).toBeInTheDocument()

    await user.selectOptions(screen.getByLabelText('Estado'), 'inactivas')

    await waitFor(() => expect(catApi.listarCategorias).toHaveBeenLastCalledWith({ activo: false }))
    await waitFor(() => expect(within(t).queryByText('Almacén')).not.toBeInTheDocument())
  })

  it('en celular las muestra como tarjetas', async () => {
    const user = renderPagina()
    await abrirCategorias(user)

    const tarjetas = within(screen.getByRole('list', { name: 'Categorías' })).getAllByRole(
      'listitem',
    )
    expect(tarjetas.map((t) => t.querySelector('p')!.textContent)).toEqual([
      'Almacén',
      'Bebidas',
      'Limpieza',
    ])
  })

  it('crea una categoría y valida el nombre', async () => {
    catApi.crearCategoria.mockResolvedValue(categoria(9, 'Lácteos'))
    const user = renderPagina()
    await abrirCategorias(user)

    await user.click(screen.getByRole('button', { name: 'Nueva categoría' }))
    const d = within(dialogo())
    await user.click(d.getByRole('button', { name: 'Crear categoría' }))
    expect(await d.findByText('Ingresá el nombre de la categoría')).toBeInTheDocument()

    await user.type(d.getByLabelText('Nombre'), 'Lácteos')
    await user.click(d.getByRole('button', { name: 'Crear categoría' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(catApi.crearCategoria).toHaveBeenCalledWith({ nombre: 'Lácteos' })
    expect(toast.success).toHaveBeenCalledWith('Categoría Lácteos creada.', expect.anything())
  })

  it('muestra el nombre repetido debajo del campo', async () => {
    catApi.editarCategoria.mockRejectedValue(
      errorHttp(400, { nombre: ['Ya existe una categoría con este nombre.'] }),
    )
    const user = renderPagina()
    const t = await abrirCategorias(user)

    await user.click(within(t).getByRole('button', { name: 'Editar Almacén' }))
    const d = within(dialogo())
    expect(d.getByLabelText('Nombre')).toHaveValue('Almacén')
    await user.clear(d.getByLabelText('Nombre'))
    await user.type(d.getByLabelText('Nombre'), 'limpieza')
    await user.click(d.getByRole('button', { name: 'Guardar cambios' }))

    expect(await d.findByText('Ya existe una categoría con este nombre.')).toBeInTheDocument()
    expect(catApi.editarCategoria).toHaveBeenCalledWith(1, { nombre: 'limpieza' })
  })

  it('el 409 al desactivar dice cuántos productos activos tiene', async () => {
    const detalle =
      'No se puede desactivar la categoría Almacén: tiene 2 producto(s) activo(s). Pasalos a otra categoría o desactivalos primero.'
    catApi.desactivarCategoria.mockRejectedValue(errorHttp(409, { codigo: 'RN-09', detalle }))
    const user = renderPagina()
    const t = await abrirCategorias(user)

    await user.click(within(t).getByRole('button', { name: 'Desactivar Almacén' }))
    await user.click(within(dialogo()).getByRole('button', { name: 'Desactivar' }))

    expect(await within(dialogo()).findByRole('alert')).toHaveTextContent(
      'tiene 2 producto(s) activo(s)',
    )
    expect(catApi.desactivarCategoria).toHaveBeenCalledWith(1)
  })

  it('activa una categoría inactiva', async () => {
    catApi.activarCategoria.mockResolvedValue({ ...BEBIDAS, activo: true })
    const user = renderPagina()
    const t = await abrirCategorias(user)

    await user.click(within(t).getByRole('button', { name: 'Activar Bebidas' }))
    await user.click(within(dialogo()).getByRole('button', { name: 'Activar' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(catApi.activarCategoria).toHaveBeenCalledWith(3)
    expect(toast.success).toHaveBeenCalledWith('Categoría Bebidas activada.', expect.anything())
  })
})
