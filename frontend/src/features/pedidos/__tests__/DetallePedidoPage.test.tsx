import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as pedidosApi from '../../../api/pedidos'
import { crearQueryClient } from '../../../lib/queryClient'
import { DetallePedidoPage } from '../DetallePedidoPage'
import { errorHttp, PEDIDO } from './datos'

vi.mock('../../../api/pedidos', () => ({
  cambiarEstado: vi.fn(),
  crearPedido: vi.fn(),
  listarPedidos: vi.fn(),
  obtenerPedido: vi.fn(),
  obtenerProximaEntrega: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(pedidosApi)

function renderDetalle(ruta = '/mis-pedidos/77') {
  const router = createMemoryRouter(
    [
      { path: '/mis-pedidos/:id', element: <DetallePedidoPage /> },
      { path: '/mis-pedidos', element: <p>Pantalla de mis pedidos</p> },
      { path: '/pedidos/:id', element: <DetallePedidoPage perspectiva="distribuidora" /> },
      { path: '/pedidos', element: <p>Pantalla de pedidos</p> },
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

beforeEach(() => {
  vi.clearAllMocks()
  api.obtenerPedido.mockResolvedValue(PEDIDO)
})

describe('detalle del pedido', () => {
  it('pide el pedido de la URL y lo muestra', async () => {
    renderDetalle()

    expect(await screen.findByRole('heading', { name: 'Pedido A-1001' })).toBeInTheDocument()
    expect(api.obtenerPedido).toHaveBeenCalledWith(77)
    expect(screen.getByRole('list', { name: 'Productos del pedido' })).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Historial de estados' })).toBeInTheDocument()
  })

  it('tiene un link para volver a Mis pedidos', async () => {
    const { user, router } = renderDetalle()
    await screen.findByRole('heading', { name: 'Pedido A-1001' })

    await user.click(screen.getByRole('link', { name: /Mis pedidos/ }))

    expect(router.state.location.pathname).toBe('/mis-pedidos')
  })

  it('un pedido inexistente o ajeno (404) muestra "No encontramos ese pedido", sin toast', async () => {
    api.obtenerPedido.mockRejectedValue(errorHttp(404, { detail: 'No encontrado.' }))
    const { user, router } = renderDetalle()

    expect(
      await screen.findByRole('heading', { name: 'No encontramos ese pedido' }),
    ).toBeInTheDocument()
    expect(toast.error).not.toHaveBeenCalled()
    await user.click(screen.getByRole('link', { name: 'Ir a Mis pedidos' }))
    expect(router.state.location.pathname).toBe('/mis-pedidos')
  })

  it.each(['abc', '0', '-3', '1.5'])(
    'con un id inválido (%s) no pide nada y dice que no existe',
    async (id) => {
      renderDetalle(`/mis-pedidos/${id}`)

      expect(screen.getByRole('heading', { name: 'No encontramos ese pedido' })).toBeInTheDocument()
      expect(api.obtenerPedido).not.toHaveBeenCalled()
    },
  )

  it('otro error permite reintentar', async () => {
    api.obtenerPedido.mockRejectedValueOnce(errorHttp(403, { detail: 'Sin permiso.' }))
    const { user } = renderDetalle()

    expect(await screen.findByRole('alert')).toHaveTextContent('Sin permiso.')
    await user.click(screen.getByRole('button', { name: 'Reintentar' }))

    expect(await screen.findByRole('heading', { name: 'Pedido A-1001' })).toBeInTheDocument()
  })

  it('para la distribuidora: muestra el comercio, su texto de corte y vuelve a Pedidos', async () => {
    const { user, router } = renderDetalle('/pedidos/77')

    expect(await screen.findByRole('heading', { name: 'Pedido A-1001' })).toBeInTheDocument()
    expect(screen.getByRole('banner')).toHaveTextContent('Almacén Doña Rosa')
    expect(screen.getByText(/Se puede modificar o cancelar hasta/)).toBeInTheDocument()
    expect(screen.queryByText(/Podés/)).not.toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: /Pedidos/ }))
    expect(router.state.location.pathname).toBe('/pedidos')
  })

  it('para la distribuidora, un 404 lleva a Pedidos', async () => {
    api.obtenerPedido.mockRejectedValue(errorHttp(404, { detail: 'No encontrado.' }))
    renderDetalle('/pedidos/77')

    expect(await screen.findByRole('link', { name: 'Ir a Pedidos' })).toHaveAttribute(
      'href',
      '/pedidos',
    )
  })
})

describe('Acciones de estado en el detalle (ADMIN y OPERADOR)', () => {
  it('la distribuidora ve el siguiente paso y al aplicarlo el detalle se actualiza', async () => {
    // Después del cambio, el backend ya lo devuelve en preparación (se vuelve a pedir).
    const enPreparacion = { ...PEDIDO, estado: 'EN_PREPARACION' as const }
    api.obtenerPedido.mockResolvedValueOnce(PEDIDO).mockResolvedValue(enPreparacion)
    api.cambiarEstado.mockResolvedValue(enPreparacion)
    const { user } = renderDetalle('/pedidos/77')

    await user.click(await screen.findByRole('button', { name: 'Pasar a preparación: A-1001' }))

    expect(api.cambiarEstado).toHaveBeenCalledWith(77, 'EN_PREPARACION', '')
    expect(await screen.findByRole('button', { name: 'Despachar: A-1001' })).toBeVisible()
    expect(toast.success).toHaveBeenCalledWith('A-1001 pasó a «En preparación»', expect.anything())
  })

  it('un pedido despachado ofrece «Marcar entregado» y «No entregado»', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, estado: 'DESPACHADO', puede_modificar: false })
    renderDetalle('/pedidos/77')

    expect(await screen.findByRole('button', { name: 'Marcar entregado: A-1001' })).toBeVisible()
    expect(screen.getByRole('button', { name: 'No entregado: A-1001' })).toBeVisible()
  })

  it('«No entregado» avisa aunque el pedido quede final y los botones desaparezcan', async () => {
    const despachado = { ...PEDIDO, estado: 'DESPACHADO' as const, puede_modificar: false }
    const noEntregado = { ...despachado, estado: 'NO_ENTREGADO' as const }
    api.obtenerPedido.mockResolvedValueOnce(despachado).mockResolvedValue(noEntregado)
    api.cambiarEstado.mockResolvedValue(noEntregado)
    const { user } = renderDetalle('/pedidos/77')

    await user.click(await screen.findByRole('button', { name: 'No entregado: A-1001' }))
    await user.click(screen.getByRole('button', { name: 'Marcar no entregado' }))

    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith('A-1001 pasó a «No entregado»', expect.anything()),
    )
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.queryByRole('button', { name: /: A-1001$/ })).toBeNull()
  })

  it('un pedido en un estado final no tiene acciones de estado', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, estado: 'ENTREGADO', puede_modificar: false })
    renderDetalle('/pedidos/77')

    await screen.findByRole('heading', { name: 'Pedido A-1001' })
    expect(screen.queryByRole('button', { name: /A-1001/ })).toBeNull()
  })

  it('el CLIENTE no ve acciones de estado en su pedido', async () => {
    api.obtenerPedido.mockResolvedValue(PEDIDO)
    renderDetalle('/mis-pedidos/77')

    await screen.findByRole('heading', { name: 'Pedido A-1001' })
    expect(screen.queryByRole('button', { name: /Pasar a preparación/ })).toBeNull()
  })
})
