import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as pedidosApi from '../../../api/pedidos'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Paginado } from '../../../types/api'
import type { PedidoResumen } from '../../../types/pedido'
import { MisPedidosPage } from '../MisPedidosPage'
import { errorHttp, resumen } from './datos'

vi.mock('../../../api/pedidos', () => ({
  crearPedido: vi.fn(),
  listarPedidos: vi.fn(),
  obtenerPedido: vi.fn(),
  obtenerProximaEntrega: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(pedidosApi)

function pagina(
  results: PedidoResumen[],
  extra: Partial<Paginado<PedidoResumen>> = {},
): Paginado<PedidoResumen> {
  return { count: results.length, next: null, previous: null, results, ...extra }
}

const NUEVO = resumen(3, { fecha_entrega: '2026-12-11', total: '164000.00', cantidad_items: 1 })
const ENTREGADO = resumen(2, { estado: 'ENTREGADO' })
const CANCELADO = resumen(1, { estado: 'CANCELADO', fecha_entrega: '2026-12-04' })

function renderLista(ruta = '/mis-pedidos') {
  const router = createMemoryRouter(
    [
      { path: '/mis-pedidos', element: <MisPedidosPage /> },
      { path: '/mis-pedidos/:id', element: <p>Pantalla del detalle</p> },
      { path: '/catalogo', element: <p>Pantalla del catálogo</p> },
    ],
    { initialEntries: [ruta] },
  )
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return { user: userEvent.setup(), router }
}

const lista = () => screen.findByRole('list', { name: 'Pedidos' })
const chips = () => screen.getByRole('group', { name: 'Filtrar por estado' })
const ultimaLlamada = () => api.listarPedidos.mock.calls.at(-1)![0]

beforeEach(() => {
  vi.clearAllMocks()
  api.listarPedidos.mockResolvedValue(pagina([NUEVO, ENTREGADO, CANCELADO]))
})

describe('Mis pedidos', () => {
  it('muestra los pedidos en el orden del servidor (más nuevo primero)', async () => {
    renderLista()

    const tarjetas = within(await lista()).getAllByRole('article')
    expect(tarjetas.map((t) => t.getAttribute('aria-label'))).toEqual([
      'Pedido A-1003',
      'Pedido A-1002',
      'Pedido A-1001',
    ])
    expect(screen.getByText('3 pedidos')).toBeInTheDocument()
    expect(api.listarPedidos).toHaveBeenCalledWith({ page: 1 })
  })

  it('cada tarjeta tiene número, fecha de entrega, estado, cantidad de productos y total', async () => {
    renderLista()
    await lista()

    const nuevo = screen.getByRole('article', { name: 'Pedido A-1003' })
    expect(nuevo).toHaveTextContent('A-1003')
    expect(nuevo).toHaveTextContent('Entrega: viernes, 11 de diciembre')
    expect(nuevo).toHaveTextContent('Confirmado')
    expect(nuevo).toHaveTextContent('1 producto')
    expect(nuevo).toHaveTextContent(/\$\s164\.000,00/)
    expect(screen.getByRole('article', { name: 'Pedido A-1002' })).toHaveTextContent('Entregado')
    expect(screen.getByRole('article', { name: 'Pedido A-1001' })).toHaveTextContent('Cancelado')
  })

  it('cada tarjeta lleva al detalle', async () => {
    const { user, router } = renderLista()
    await lista()

    await user.click(screen.getByRole('link', { name: /A-1002/ }))

    expect(router.state.location.pathname).toBe('/mis-pedidos/2')
  })

  it('filtra por estado y lo guarda en la URL', async () => {
    const { user, router } = renderLista()
    await lista()
    api.listarPedidos.mockResolvedValue(pagina([ENTREGADO]))

    await user.click(within(chips()).getByRole('button', { name: 'Entregado' }))

    expect(ultimaLlamada()).toEqual({ estado: 'ENTREGADO', page: 1 })
    expect(router.state.location.search).toBe('?estado=ENTREGADO')
    expect(within(chips()).getByRole('button', { name: 'Entregado' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(await screen.findByText('1 pedido')).toBeInTheDocument()

    await user.click(within(chips()).getByRole('button', { name: 'Todos' }))
    expect(ultimaLlamada()).toEqual({ page: 1 })
    expect(router.state.location.search).toBe('')
  })

  it('los chips son Todos y los seis estados', async () => {
    renderLista()
    await lista()

    expect(
      within(chips())
        .getAllByRole('button')
        .map((b) => b.textContent),
    ).toEqual([
      'Todos',
      'Confirmado',
      'En preparación',
      'Despachado',
      'Entregado',
      'No entregado',
      'Cancelado',
    ])
  })

  it('toma el estado de la URL', async () => {
    renderLista('/mis-pedidos?estado=DESPACHADO')
    await lista()
    expect(ultimaLlamada()).toEqual({ estado: 'DESPACHADO', page: 1 })
  })

  it('un estado inválido en la URL muestra todos', async () => {
    renderLista('/mis-pedidos?estado=PERDIDO')
    await lista()
    expect(ultimaLlamada()).toEqual({ page: 1 })
    expect(within(chips()).getByRole('button', { name: 'Todos' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })

  it('"Cargar más" suma la página siguiente', async () => {
    api.listarPedidos
      .mockResolvedValueOnce(pagina([NUEVO, ENTREGADO], { count: 3, next: 'http://x/?page=2' }))
      .mockResolvedValueOnce(pagina([CANCELADO], { count: 3, previous: 'http://x/' }))
    const { user } = renderLista()
    await lista()
    expect(screen.getByText('Mostrando 2 de 3')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Cargar más pedidos' }))

    expect(await screen.findByRole('article', { name: 'Pedido A-1001' })).toBeInTheDocument()
    expect(ultimaLlamada()).toEqual({ page: 2 })
    expect(within(await lista()).getAllByRole('article')).toHaveLength(3)
    expect(screen.queryByRole('button', { name: 'Cargar más pedidos' })).not.toBeInTheDocument()
  })

  it('sin pedidos invita a ir al catálogo', async () => {
    api.listarPedidos.mockResolvedValue(pagina([]))
    const { user, router } = renderLista()

    expect(await screen.findByText('Todavía no hiciste pedidos')).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Ir al catálogo' }))
    expect(router.state.location.pathname).toBe('/catalogo')
  })

  it('sin pedidos en el estado elegido, ofrece ver todos', async () => {
    api.listarPedidos.mockResolvedValue(pagina([]))
    const { user, router } = renderLista('/mis-pedidos?estado=NO_ENTREGADO')

    expect(await screen.findByText('No tenés pedidos en estado «No entregado»')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Ver todos los pedidos' }))
    expect(router.state.location.search).toBe('')
  })

  it('un error se muestra en la pantalla (sin toast) y permite reintentar', async () => {
    api.listarPedidos.mockRejectedValueOnce(errorHttp(403, { detail: 'Sin permiso.' }))
    const { user } = renderLista()

    expect(await screen.findByRole('alert')).toHaveTextContent('Sin permiso.')
    expect(toast.error).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(await lista()).toBeInTheDocument()
  })
})
