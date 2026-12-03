import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as pedidosApi from '../../../api/pedidos'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Pedido } from '../../../types/pedido'
import { ConfirmacionPage } from '../ConfirmacionPage'

vi.mock('../../../api/pedidos', () => ({
  crearPedido: vi.fn(),
  obtenerPedido: vi.fn(),
  obtenerProximaEntrega: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(pedidosApi)

const PEDIDO: Pedido = {
  id: 77,
  numero: 'A-1001',
  cliente: 5,
  comercio: 'Almacén Doña Rosa',
  zona: 'Zona Norte',
  monto_minimo: '50000.00',
  fecha_entrega: '2026-12-08',
  corte: '2026-12-07T18:00:00-03:00',
  puede_modificar: true,
  puede_cancelar: true,
  estado: 'CONFIRMADO',
  total: '97000.00',
  observaciones: '',
  items: [
    {
      producto: 10,
      codigo: 'YER-1',
      nombre: 'Yerba 1kg',
      presentacion: 'Bulto x10',
      cantidad: 2,
      precio_unitario: '38500.00',
      subtotal: '77000.00',
    },
  ],
  historial: [],
  modificaciones: [],
}

const config = { headers: new AxiosHeaders() } as InternalAxiosRequestConfig

function renderConfirmacion(estado?: { fechaEsperada?: string }) {
  const router = createMemoryRouter(
    [
      { path: '/carrito/confirmado/:id', element: <ConfirmacionPage /> },
      { path: '/mis-pedidos/:id', element: <p>Detalle del pedido 77</p> },
      { path: '/catalogo', element: <p>Pantalla del catálogo</p> },
    ],
    { initialEntries: [{ pathname: '/carrito/confirmado/77', state: estado ?? null }] },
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

describe('confirmación del pedido', () => {
  it('muestra número, fecha de entrega, total real y hasta cuándo se puede modificar', async () => {
    renderConfirmacion()

    expect(await screen.findByRole('heading', { name: '¡Pedido confirmado!' })).toHaveFocus()
    expect(api.obtenerPedido).toHaveBeenCalledWith(77)
    expect(screen.getByText('A-1001')).toBeInTheDocument()
    expect(screen.getByText('martes, 8 de diciembre')).toBeInTheDocument()
    expect(screen.getByText('1 producto · 2 bultos')).toBeInTheDocument()
    expect(screen.getByText(/\$\s97\.000,00/)).toBeInTheDocument()
    expect(
      screen.getByText(
        'Podés modificarlo o cancelarlo hasta el lunes, 7 de diciembre a las 18:00.',
      ),
    ).toBeInTheDocument()
  })

  it('linkea al detalle del pedido y al catálogo', async () => {
    const { user, router } = renderConfirmacion()

    expect(await screen.findByRole('link', { name: 'Volver al catálogo' })).toHaveAttribute(
      'href',
      '/catalogo',
    )
    await user.click(screen.getByRole('link', { name: 'Ver el pedido' }))

    expect(router.state.location.pathname).toBe('/mis-pedidos/77')
    expect(screen.getByText('Detalle del pedido 77')).toBeInTheDocument()
  })

  it('si ya pasó el corte no ofrece modificarlo', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, puede_modificar: false })
    renderConfirmacion()

    await screen.findByRole('heading', { name: '¡Pedido confirmado!' })
    expect(screen.queryByText(/Podés modificarlo/)).not.toBeInTheDocument()
  })

  it('si la fecha cambió respecto de la que mostraba el carrito, lo avisa', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, fecha_entrega: '2026-12-11' })
    renderConfirmacion({ fechaEsperada: '2026-12-08' })

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'va en el reparto siguiente: el viernes, 11 de diciembre',
    )
  })

  it('con la misma fecha no avisa nada', async () => {
    renderConfirmacion({ fechaEsperada: '2026-12-08' })

    await screen.findByRole('heading', { name: '¡Pedido confirmado!' })
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('un pedido que no existe (404) muestra el error y permite reintentar', async () => {
    api.obtenerPedido.mockRejectedValue(
      new AxiosError('HTTP 404', AxiosError.ERR_BAD_REQUEST, config, null, {
        status: 404,
        data: { detail: 'No encontrado.' },
        statusText: '404',
        headers: new AxiosHeaders(),
        config,
      }),
    )
    renderConfirmacion()

    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reintentar' })).toBeInTheDocument()
  })
})
