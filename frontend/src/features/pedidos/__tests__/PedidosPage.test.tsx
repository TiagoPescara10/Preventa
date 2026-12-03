import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as clientesApi from '../../../api/clientes'
import * as pedidosApi from '../../../api/pedidos'
import * as zonasApi from '../../../api/zonas'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Paginado } from '../../../types/api'
import type { Cliente } from '../../../types/cliente'
import type { PedidoResumen } from '../../../types/pedido'
import type { Zona } from '../../../types/zona'
import { PedidosPage } from '../PedidosPage'
import { resumen } from './datos'

vi.mock('../../../api/pedidos', () => ({ listarPedidos: vi.fn() }))
vi.mock('../../../api/zonas', () => ({ listarZonas: vi.fn() }))
vi.mock('../../../api/clientes', () => ({ obtenerCliente: vi.fn() }))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(pedidosApi)

const ROSA = resumen(1, { comercio: 'Almacén Doña Rosa', cliente: 5, zona: 'Norte' })
const MITRE = resumen(2, {
  comercio: 'Despensa Mitre',
  cliente: 6,
  zona: 'Sur',
  estado: 'ENTREGADO',
  fecha_entrega: '2026-12-11',
  total: '120000.00',
})

function pagina(
  results: PedidoResumen[],
  extra: Partial<Paginado<PedidoResumen>> = {},
): Paginado<PedidoResumen> {
  return { count: results.length, next: null, previous: null, results, ...extra }
}

function renderPedidos(ruta = '/pedidos') {
  const router = createMemoryRouter(
    [
      { path: '/pedidos', element: <PedidosPage /> },
      { path: '/pedidos/nuevo', element: <p>Pantalla de nuevo pedido</p> },
      { path: '/pedidos/:id', element: <p>Pantalla del detalle</p> },
    ],
    { initialEntries: [ruta] },
  )
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  const url = () => new URLSearchParams(router.state.location.search)
  return { user: userEvent.setup(), router, url }
}

const tabla = () => screen.findByRole('table', { name: 'Pedidos' })
const ultimaLlamada = () => api.listarPedidos.mock.calls.at(-1)![0]

beforeEach(() => {
  vi.clearAllMocks()
  api.listarPedidos.mockResolvedValue(pagina([ROSA, MITRE]))
  vi.mocked(zonasApi.listarZonas).mockResolvedValue([
    { id: 1, nombre: 'Norte', activo: true },
    { id: 2, nombre: 'Sur', activo: true },
  ] as Zona[])
  vi.mocked(clientesApi.obtenerCliente).mockResolvedValue({
    id: 5,
    nombre_fantasia: 'Almacén Doña Rosa',
  } as Cliente)
})

describe('Pedidos de la distribuidora', () => {
  it('muestra todos los pedidos con número, entrega, comercio, zona, estado y total', async () => {
    renderPedidos()
    await tabla()

    const fila = screen.getByRole('row', { name: 'Pedido A-1002' })
    expect(fila).toHaveTextContent('viernes 11/12')
    expect(fila).toHaveTextContent('Despensa Mitre')
    expect(fila).toHaveTextContent('Sur')
    expect(fila).toHaveTextContent('Entregado')
    expect(fila).toHaveTextContent(/\$\s120\.000,00/)
    expect(api.listarPedidos).toHaveBeenCalledWith({ page: 1 })
  })

  it('mantiene el botón «Nuevo pedido»', async () => {
    renderPedidos()

    expect(screen.getByRole('link', { name: 'Nuevo pedido' })).toHaveAttribute(
      'href',
      '/pedidos/nuevo',
    )
  })

  it('cada fila lleva al detalle, con el enlace del número o tocando la fila', async () => {
    const { user, router } = renderPedidos()
    await tabla()

    expect(screen.getByRole('link', { name: 'A-1001' })).toHaveAttribute('href', '/pedidos/1')
    await user.click(within(screen.getByRole('row', { name: 'Pedido A-1002' })).getByText('Sur'))

    expect(router.state.location.pathname).toBe('/pedidos/2')
  })

  it('lee los filtros de la URL y los manda al listado', async () => {
    renderPedidos(
      '/pedidos?search=rosa&zona=1&cliente=5&estado=CONFIRMADO' +
        '&fecha_desde=2026-12-01&fecha_hasta=2026-12-31&page=2',
    )
    await tabla()

    expect(ultimaLlamada()).toEqual({
      search: 'rosa',
      zona: 1,
      cliente: 5,
      estado: 'CONFIRMADO',
      fecha_desde: '2026-12-01',
      fecha_hasta: '2026-12-31',
      page: 2,
    })
    expect(screen.getByLabelText('Buscar')).toHaveValue('rosa')
    expect(screen.getByLabelText('Estado')).toHaveValue('CONFIRMADO')
  })

  it('zona, estado y fechas se guardan en la URL y vuelven a la primera página', async () => {
    const { user, url } = renderPedidos('/pedidos?page=3')
    await tabla()
    await screen.findByRole('option', { name: 'Sur' })

    await user.selectOptions(screen.getByLabelText('Zona'), 'Sur')
    await user.selectOptions(screen.getByLabelText('Estado'), 'Despachado')
    fireEvent.change(screen.getByLabelText('Entrega desde'), { target: { value: '2026-12-01' } })
    fireEvent.change(screen.getByLabelText('Entrega hasta'), { target: { value: '2026-12-15' } })

    expect(Object.fromEntries(url())).toEqual({
      zona: '2',
      estado: 'DESPACHADO',
      fecha_desde: '2026-12-01',
      fecha_hasta: '2026-12-15',
    })
    await waitFor(() =>
      expect(ultimaLlamada()).toMatchObject({
        zona: 2,
        estado: 'DESPACHADO',
        fecha_desde: '2026-12-01',
        fecha_hasta: '2026-12-15',
        page: 1,
      }),
    )
  })

  it('la búsqueda pasa a la URL cuando se deja de escribir', async () => {
    const { user, url } = renderPedidos()
    await tabla()

    await user.type(screen.getByLabelText('Buscar'), 'mitre')

    await waitFor(() => expect(url().get('search')).toBe('mitre'))
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ search: 'mitre' }))
  })

  it('un rango de fechas al revés muestra el error y no pide nada', async () => {
    renderPedidos('/pedidos?fecha_desde=2026-12-15&fecha_hasta=2026-12-01')

    expect(
      await screen.findByText('La fecha hasta no puede ser anterior a la fecha desde.'),
    ).toBeVisible()
    expect(screen.getByLabelText('Entrega hasta')).toHaveAttribute('aria-invalid', 'true')
    expect(api.listarPedidos).not.toHaveBeenCalled()
  })

  it('«Ver sus pedidos» filtra por ese comercio y lo muestra como chip', async () => {
    const { user, url } = renderPedidos()
    await tabla()

    await user.click(
      screen.getByRole('button', { name: 'Ver solo los pedidos de Almacén Doña Rosa' }),
    )

    expect(url().get('cliente')).toBe('5')
    expect(await screen.findByText('Comercio: Almacén Doña Rosa')).toBeVisible()
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ cliente: 5 }))
    await user.click(screen.getByRole('button', { name: 'Quitar el filtro de Almacén Doña Rosa' }))
    expect(url().has('cliente')).toBe(false)
  })

  it('pagina con Siguiente y guarda la página en la URL', async () => {
    api.listarPedidos.mockResolvedValue(pagina([ROSA, MITRE], { count: 45, next: 'x' }))
    const { user, url } = renderPedidos()
    await tabla()

    await user.click(screen.getByRole('button', { name: 'Siguiente' }))

    expect(url().get('page')).toBe('2')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ page: 2 }))
  })

  it('sin resultados con filtros, ofrece limpiarlos', async () => {
    api.listarPedidos.mockResolvedValue(pagina([]))
    const { user, url } = renderPedidos('/pedidos?estado=CANCELADO')

    expect(await screen.findByText('No hay pedidos que coincidan con los filtros.')).toBeVisible()
    await user.click(screen.getAllByRole('button', { name: 'Limpiar filtros' })[0]!)

    expect(url().toString()).toBe('')
  })
})
