import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as pedidosApi from '../../../api/pedidos'
import { crearQueryClient } from '../../../lib/queryClient'
import { esperarSinViolaciones } from '../../../test/axe'
import { DetallePedidoPage } from '../DetallePedidoPage'
import { errorHttp, PEDIDO } from './datos'

vi.mock('../../../api/pedidos', () => ({
  cambiarEstado: vi.fn(),
  cancelarPedido: vi.fn(),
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

const ANTES_DEL_CORTE = '2099-12-07T18:00:00-03:00'
const PASADO_EL_CORTE = '2020-12-07T18:00:00-03:00'

describe('Modificar y cancelar desde el detalle', () => {
  it('el CLIENTE ve «Modificar pedido» y «Cancelar pedido» antes del corte', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, corte: ANTES_DEL_CORTE })
    renderDetalle('/mis-pedidos/77')

    expect(await screen.findByRole('link', { name: 'Modificar pedido' })).toHaveAttribute(
      'href',
      '/mis-pedidos/77/modificar',
    )
    expect(screen.getByRole('button', { name: 'Cancelar pedido' })).toBeVisible()
  })

  it('la distribuidora modifica en /pedidos/:id/modificar', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, corte: ANTES_DEL_CORTE })
    renderDetalle('/pedidos/77')

    expect(await screen.findByRole('link', { name: 'Modificar pedido' })).toHaveAttribute(
      'href',
      '/pedidos/77/modificar',
    )
  })

  it('antes del corte cancela con motivo opcional y el detalle se actualiza', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, corte: ANTES_DEL_CORTE })
    const cancelado = {
      ...PEDIDO,
      estado: 'CANCELADO' as const,
      puede_modificar: false,
      puede_cancelar: false,
    }
    api.cancelarPedido.mockResolvedValue(cancelado)
    const { user } = renderDetalle('/mis-pedidos/77')

    await user.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))
    const dialogo = screen.getByRole('dialog', { name: '¿Cancelar el pedido A-1001?' })
    expect(dialogo).toHaveTextContent('Los productos vuelven al stock y no se puede deshacer.')
    expect(within(dialogo).getByLabelText('Motivo (opcional)')).not.toHaveAttribute('aria-required')
    api.obtenerPedido.mockResolvedValue(cancelado)
    await user.click(within(dialogo).getByRole('button', { name: 'Cancelar pedido' }))

    expect(api.cancelarPedido).toHaveBeenCalledWith(77, '')
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(toast.success).toHaveBeenCalledWith('Se canceló el pedido A-1001', expect.anything())
    expect(await screen.findByText('Cancelado', { selector: 'span' })).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Cancelar pedido' })).toBeNull()
  })

  it('el diálogo se cierra apenas responde, sin esperar a que se recarguen las pantallas', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, corte: ANTES_DEL_CORTE })
    api.cancelarPedido.mockResolvedValue({ ...PEDIDO, estado: 'CANCELADO', puede_cancelar: false })
    const { user } = renderDetalle('/mis-pedidos/77')
    await user.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))
    // El refresco posterior queda colgado.
    api.obtenerPedido.mockReturnValue(new Promise(() => {}))

    await user.click(
      within(screen.getByRole('dialog')).getByRole('button', { name: 'Cancelar pedido' }),
    )

    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('el ADMIN cancela en preparación: el motivo es obligatorio en el formulario', async () => {
    api.obtenerPedido.mockResolvedValue({
      ...PEDIDO,
      corte: ANTES_DEL_CORTE,
      estado: 'EN_PREPARACION',
      puede_modificar: false,
      puede_cancelar: true,
    })
    api.cancelarPedido.mockResolvedValue({ ...PEDIDO, estado: 'CANCELADO' })
    const { user } = renderDetalle('/pedidos/77')

    expect(await screen.findByText(/Todavía se puede cancelar, con el motivo/)).toBeVisible()
    await user.click(screen.getByRole('button', { name: 'Cancelar pedido' }))
    const dialogo = screen.getByRole('dialog')
    expect(dialogo).toHaveTextContent('El pedido ya está en preparación: el motivo es obligatorio')
    const motivo = within(dialogo).getByLabelText('Motivo')
    await user.type(motivo, '   ')
    await user.click(within(dialogo).getByRole('button', { name: 'Cancelar pedido' }))

    expect(await within(dialogo).findByText(/Escribí el motivo/)).toBeVisible()
    expect(motivo).toHaveAttribute('aria-invalid', 'true')
    expect(api.cancelarPedido).not.toHaveBeenCalled()

    await user.clear(motivo)
    await user.type(motivo, '  El comercio cerró  ')
    await user.click(within(dialogo).getByRole('button', { name: 'Cancelar pedido' }))
    expect(api.cancelarPedido).toHaveBeenCalledWith(77, 'El comercio cerró')
  })

  it('pasado el corte el motivo también es obligatorio para el ADMIN', async () => {
    api.obtenerPedido.mockResolvedValue({
      ...PEDIDO,
      corte: PASADO_EL_CORTE,
      puede_modificar: false,
      puede_cancelar: true,
    })
    const { user } = renderDetalle('/pedidos/77')

    await user.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))

    expect(screen.getByRole('dialog')).toHaveTextContent(
      'Ya pasó el corte: el motivo es obligatorio',
    )
    expect(screen.queryByRole('link', { name: 'Modificar pedido' })).toBeNull()
  })

  it('el 400 de RN-11 del backend queda debajo del motivo', async () => {
    // El diálogo se abrió antes del corte (motivo opcional) y el corte pasó mientras tanto.
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, corte: ANTES_DEL_CORTE })
    api.cancelarPedido.mockRejectedValueOnce(
      errorHttp(400, {
        codigo: 'RN-11',
        detalle:
          'Escribí el motivo de la cancelación: es obligatorio pasado el corte o con el pedido en preparación.',
      }),
    )
    const { user } = renderDetalle('/pedidos/77')

    await user.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))
    const dialogo = screen.getByRole('dialog')
    await user.click(within(dialogo).getByRole('button', { name: 'Cancelar pedido' }))

    expect(within(dialogo).getByLabelText('Motivo (opcional)')).toHaveAccessibleDescription(
      /Escribí el motivo de la cancelación/,
    )
  })

  it('si al CLIENTE se le pasó el corte con el diálogo abierto, el 409 se lee claro', async () => {
    api.obtenerPedido.mockResolvedValue({ ...PEDIDO, corte: ANTES_DEL_CORTE })
    api.cancelarPedido.mockRejectedValueOnce(
      errorHttp(409, {
        codigo: 'RN-03',
        detalle:
          'Ya pasó el corte del pedido A-1001 (lunes 7/12 a las 18:00): ya no se puede cancelar. ' +
          'Si necesitás cancelarlo, comunicate con la distribuidora.',
      }),
    )
    const { user } = renderDetalle('/mis-pedidos/77')

    await user.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))
    const dialogo = screen.getByRole('dialog')
    api.obtenerPedido.mockResolvedValue({
      ...PEDIDO,
      corte: PASADO_EL_CORTE,
      puede_modificar: false,
      puede_cancelar: false,
    })
    await user.click(within(dialogo).getByRole('button', { name: 'Cancelar pedido' }))

    expect(await within(dialogo).findByRole('alert')).toHaveTextContent(
      'comunicate con la distribuidora',
    )
    // Detrás, el detalle ya muestra que está bloqueado.
    expect(await screen.findByText(/ya no se puede modificar ni cancelar/)).toBeInTheDocument()
  })

  it('al CLIENTE con el pedido en preparación le explica que ya no puede cancelarlo', async () => {
    api.obtenerPedido.mockResolvedValue({
      ...PEDIDO,
      estado: 'EN_PREPARACION',
      puede_modificar: false,
      puede_cancelar: false,
    })
    renderDetalle('/mis-pedidos/77')

    expect(
      await screen.findByText(
        'Tu pedido ya está en preparación: ya no se puede modificar ni cancelar. Si necesitás cambiarlo, comunicate con la distribuidora.',
      ),
    ).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Cancelar pedido' })).toBeNull()
  })

  it('al OPERADOR pasado el corte le dice que solo un administrador puede cancelarlo', async () => {
    api.obtenerPedido.mockResolvedValue({
      ...PEDIDO,
      corte: PASADO_EL_CORTE,
      puede_modificar: false,
      puede_cancelar: false,
    })
    renderDetalle('/pedidos/77')

    expect(
      await screen.findByText(/ya no se puede modificar, y solo un administrador puede cancelarlo/),
    ).toBeVisible()
  })
})

describe('Historial de modificaciones', () => {
  it('muestra quién, cuándo, los totales y los cambios por producto', async () => {
    api.obtenerPedido.mockResolvedValue({
      ...PEDIDO,
      modificaciones: [
        {
          fecha: '2026-12-02T11:30:00-03:00',
          usuario: 'Marta Operadora',
          total_anterior: '97000.00',
          total_nuevo: '150500.00',
          cambios: [
            { producto: 10, nombre: 'Yerba 1kg', antes: 2, despues: 3 },
            { producto: 30, nombre: 'Azúcar 1kg', antes: 0, despues: 1 },
            { producto: 20, nombre: 'Aceite 900ml', antes: 1, despues: 0 },
          ],
        },
      ],
    })
    renderDetalle('/mis-pedidos/77')

    const lista = await screen.findByRole('list', { name: 'Historial de modificaciones' })
    expect(lista).toHaveTextContent('Modificado por Marta Operadora')
    expect(lista).toHaveTextContent('miércoles, 2 de diciembre a las 11:30')
    expect(lista).toHaveTextContent(/Total: \$\s97\.000,00 → \$\s150\.500,00/)
    expect(lista).toHaveTextContent('Yerba 1kg: de 2 a 3 bultos')
    expect(lista).toHaveTextContent('Azúcar 1kg: agregado, 1 bulto')
    expect(lista).toHaveTextContent('Aceite 900ml: quitado (tenía 1 bulto)')
    // Junto a la línea de tiempo de estados.
    expect(screen.getByRole('list', { name: 'Historial de estados' })).toBeInTheDocument()
  })

  it('sin modificaciones lo dice', async () => {
    api.obtenerPedido.mockResolvedValue(PEDIDO)
    renderDetalle('/mis-pedidos/77')

    expect(await screen.findByText('Sin modificaciones.')).toBeVisible()
  })
})

describe('accesibilidad de cancelar con motivo (axe-core)', () => {
  it('diálogo abierto y con el error del motivo obligatorio', async () => {
    api.obtenerPedido.mockResolvedValue({
      ...PEDIDO,
      estado: 'EN_PREPARACION',
      puede_cancelar: true,
    })
    const { user } = renderDetalle('/pedidos/77')
    await user.click(await screen.findByRole('button', { name: 'Cancelar pedido' }))
    const dialogo = screen.getByRole('dialog')
    await esperarSinViolaciones()

    await user.click(within(dialogo).getByRole('button', { name: 'Cancelar pedido' }))
    await within(dialogo).findByText(/Escribí el motivo/)
    await esperarSinViolaciones()
  })
})
