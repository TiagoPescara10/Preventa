import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as catalogoApi from '../../../api/catalogo'
import * as clientesApi from '../../../api/clientes'
import * as pedidosApi from '../../../api/pedidos'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Rol } from '../../../types/usuario'
import type { ItemCatalogo } from '../../../types/catalogo'
import type { Cliente } from '../../../types/cliente'
import type { Pedido } from '../../../types/pedido'
import { AuthContext, type AuthContextValue } from '../../auth/AuthContext'
import { DetallePedidoPage } from '../DetallePedidoPage'
import { ModificarPedidoPage } from '../ModificarPedidoPage'
import { errorHttp, PEDIDO } from './datos'

vi.mock('../../../api/pedidos', () => ({
  modificarItems: vi.fn(),
  obtenerPedido: vi.fn(),
  listarPedidos: vi.fn(),
}))
vi.mock('../../../api/catalogo', () => ({
  listarCatalogo: vi.fn(),
  listarCategoriasCatalogo: vi.fn(),
}))
vi.mock('../../../api/clientes', () => ({ obtenerCliente: vi.fn() }))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const pedidos = vi.mocked(pedidosApi)
const catalogo = vi.mocked(catalogoApi)

// Yerba x2 a $38.500 y aceite x1 a $20.000 ($97.000); mínimo de Zona Norte: $50.000.
const FUTURO = '2099-12-07T18:00:00-03:00'
const BASE: Pedido = { ...PEDIDO, corte: FUTURO }

function itemCatalogo(id: number, nombre: string, precio: string): ItemCatalogo {
  return {
    id,
    codigo: `P-${id}`,
    nombre,
    presentacion: 'Bulto x10',
    categoria: { id: 1, nombre: 'Almacén' },
    precio,
    hay_stock: true,
  }
}
const AZUCAR = itemCatalogo(30, 'Azúcar 1kg', '15000.00')

function renderEditor({
  rol = 'CLIENTE',
  ruta = '/mis-pedidos/77/modificar',
}: { rol?: Rol; ruta?: string } = {}) {
  const auth: AuthContextValue = {
    usuario: { id: 1, email: 'x@example.com', nombre: 'Rosa', rol, comercio: null },
    cargando: false,
    motivoSinSesion: 'sin-sesion',
    login: vi.fn(),
    logout: vi.fn(),
    actualizarUsuario: vi.fn(),
  }
  const router = createMemoryRouter(
    [
      { path: '/mis-pedidos/:id/modificar', element: <ModificarPedidoPage /> },
      { path: '/mis-pedidos/:id', element: <DetallePedidoPage /> },
      {
        path: '/pedidos/:id/modificar',
        element: <ModificarPedidoPage perspectiva="distribuidora" />,
      },
      { path: '/pedidos/:id', element: <DetallePedidoPage perspectiva="distribuidora" /> },
    ],
    { initialEntries: [ruta] },
  )
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <AuthContext value={auth}>
        <RouterProvider router={router} />
      </AuthContext>
    </QueryClientProvider>,
  )
  return { user: userEvent.setup(), router }
}

type Usuario = ReturnType<typeof userEvent.setup>

const linea = (nombre: string) => screen.getByRole('listitem', { name: nombre })
const guardar = () => screen.getByRole('button', { name: 'Guardar cambios' })
const motivo = () => document.getElementById('editor-motivo')!

async function sumarYerba(user: Usuario) {
  await user.click(await screen.findByRole('button', { name: 'Sumar un bulto de Yerba 1kg' }))
}

beforeEach(() => {
  vi.clearAllMocks()
  pedidos.obtenerPedido.mockResolvedValue(BASE)
  pedidos.modificarItems.mockResolvedValue({ ...BASE, total: '135500.00' })
  catalogo.listarCatalogo.mockResolvedValue({
    count: 1,
    next: null,
    previous: null,
    results: [AZUCAR],
  })
  catalogo.listarCategoriasCatalogo.mockResolvedValue([])
  vi.mocked(clientesApi.obtenerCliente).mockResolvedValue({
    id: 5,
    nombre_fantasia: 'Almacén Doña Rosa',
    lista_precios: { id: 4, nombre: 'Mayorista' },
  } as Cliente)
})

describe('Modificar un pedido: el editor', () => {
  it('arranca con los ítems actuales, el corte, el aviso de precios y el mínimo', async () => {
    renderEditor()

    expect(
      await screen.findByRole('heading', { name: 'Modificar pedido A-1001' }),
    ).toBeInTheDocument()
    expect(screen.getByLabelText('Cantidad de Yerba 1kg')).toHaveValue('2')
    expect(screen.getByLabelText('Cantidad de Aceite 900ml')).toHaveValue('1')
    expect(screen.getByText(/Podés modificarlo hasta el/)).toBeVisible()
    expect(
      screen.getByText(
        /Los que agregues o a los que les cambies la cantidad toman el precio vigente/,
      ),
    ).toBeVisible()
    expect(screen.getByRole('progressbar', { name: 'Pedido mínimo' })).toHaveAttribute(
      'aria-valuemax',
      '50000',
    )
    expect(screen.getByText('Llegaste al pedido mínimo de $ 50.000,00.')).toBeVisible()
  })

  it('sin cambios no deja guardar', async () => {
    renderEditor()
    await screen.findByLabelText('Cantidad de Yerba 1kg')

    expect(guardar()).toBeDisabled()
    expect(motivo()).toHaveTextContent('Todavía no hiciste cambios.')
  })

  it('cambiar una cantidad avisa del precio vigente y guarda con PUT /items/', async () => {
    const { user, router } = renderEditor()
    await sumarYerba(user)

    expect(linea('Yerba 1kg')).toHaveTextContent(
      'Cambió la cantidad: al guardar toma el precio vigente de la lista.',
    )
    expect(linea('Aceite 900ml')).not.toHaveTextContent('precio vigente')
    expect(motivo()).toHaveTextContent('1 cambio: Yerba 1kg: de 2 a 3 bultos')
    await user.click(guardar())

    expect(pedidos.modificarItems).toHaveBeenCalledWith(77, [
      { producto: 10, cantidad: 3 },
      { producto: 20, cantidad: 1 },
    ])
    await waitFor(() => expect(router.state.location.pathname).toBe('/mis-pedidos/77'))
    expect(toast.success).toHaveBeenCalledWith(
      'Se guardaron los cambios del pedido A-1001',
      expect.anything(),
    )
  })

  it('quita productos y suma uno nuevo desde el catálogo de su lista', async () => {
    const { user } = renderEditor()
    await screen.findByLabelText('Cantidad de Yerba 1kg')

    await user.click(screen.getByRole('button', { name: 'Quitar Aceite 900ml del pedido' }))
    await user.click(screen.getByRole('button', { name: 'Ver el catálogo' }))
    await user.click(await screen.findByRole('button', { name: 'Agregar Azúcar 1kg al pedido' }))

    expect(catalogo.listarCatalogo).toHaveBeenCalledWith(
      expect.objectContaining({ lista: undefined }),
    )
    expect(linea('Azúcar 1kg')).toHaveTextContent(
      'Producto nuevo: toma el precio vigente de la lista.',
    )
    expect(screen.getByText('En el pedido: 1')).toBeVisible()
    await user.click(guardar())

    expect(pedidos.modificarItems).toHaveBeenCalledWith(77, [
      { producto: 10, cantidad: 2 },
      { producto: 30, cantidad: 1 },
    ])
  })

  it('si quedan sin productos no deja guardar y explica cómo anularlo', async () => {
    const { user } = renderEditor()
    await screen.findByLabelText('Cantidad de Yerba 1kg')

    await user.click(screen.getByRole('button', { name: 'Quitar Yerba 1kg del pedido' }))
    await user.click(screen.getByRole('button', { name: 'Quitar Aceite 900ml del pedido' }))

    expect(guardar()).toBeDisabled()
    expect(motivo()).toHaveTextContent(/si ya no lo querés, cancelalo desde el detalle/)
  })

  it('por debajo del mínimo muestra el faltante y no deja guardar', async () => {
    const { user } = renderEditor()
    await screen.findByLabelText('Cantidad de Yerba 1kg')

    await user.click(screen.getByRole('button', { name: 'Quitar Yerba 1kg del pedido' }))

    expect(screen.getByText(/Te faltan/)).toHaveTextContent(
      'Te faltan $ 30.000,00 para el pedido mínimo de $ 50.000,00 de Zona Norte.',
    )
    expect(guardar()).toBeDisabled()
    expect(motivo()).toHaveTextContent('Todavía no llegás al pedido mínimo.')
  })

  it('un error de un ítem queda en su línea', async () => {
    pedidos.modificarItems.mockRejectedValueOnce(
      errorHttp(400, {
        codigo: 'RN-06',
        detalle: 'Solo podés pedir hasta 2 bultos de Yerba 1kg.',
        item: 10,
      }),
    )
    const { user } = renderEditor()
    await sumarYerba(user)

    await user.click(guardar())

    expect(await within(linea('Yerba 1kg')).findByRole('alert')).toHaveTextContent(
      'Solo podés pedir hasta 2 bultos de Yerba 1kg.',
    )
    expect(screen.getByLabelText('Cantidad de Yerba 1kg')).toHaveValue('3')
  })

  it('el error de RN-01 se muestra arriba, sin perder lo editado', async () => {
    pedidos.modificarItems.mockRejectedValueOnce(
      errorHttp(400, {
        codigo: 'RN-01',
        detalle: 'El pedido mínimo de Zona Norte es $ 50.000. Faltan $ 1.000.',
      }),
    )
    const { user } = renderEditor()
    await sumarYerba(user)

    await user.click(guardar())

    const alerta = await screen.findByText(/El pedido mínimo de Zona Norte/)
    expect(alerta).toHaveAttribute('role', 'alert')
    // Va antes que los productos (arriba de todo).
    expect(
      alerta.compareDocumentPosition(screen.getByRole('heading', { name: 'Productos' })) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy()
    expect(screen.getByLabelText('Cantidad de Yerba 1kg')).toHaveValue('3')
  })

  it('si pasó el corte mientras editaba (409), vuelve al detalle con el motivo y lo que no se guardó', async () => {
    pedidos.modificarItems.mockRejectedValueOnce(
      errorHttp(409, {
        codigo: 'RN-03',
        detalle:
          'Ya pasó el corte del pedido A-1001 (lunes 7/12 a las 18:00): ya no se puede modificar.',
      }),
    )
    const { user, router } = renderEditor()
    await sumarYerba(user)
    // Al volver al detalle, el pedido ya no se puede modificar.
    pedidos.obtenerPedido.mockResolvedValue({
      ...BASE,
      corte: '2020-12-07T18:00:00-03:00',
      puede_modificar: false,
      puede_cancelar: false,
    })

    await user.click(guardar())

    await waitFor(() => expect(router.state.location.pathname).toBe('/mis-pedidos/77'))
    const aviso = await screen.findByText('No se guardaron los cambios.')
    const caja = aviso.closest('[role=alert]')!
    expect(caja).toHaveTextContent('Ya pasó el corte del pedido A-1001')
    expect(caja).toHaveTextContent('Yerba 1kg: de 2 a 3 bultos')
    expect(await screen.findByText(/ya no se puede modificar ni cancelar/)).toBeVisible()
    expect(screen.queryByRole('link', { name: 'Modificar pedido' })).toBeNull()
  })

  it('pregunta antes de salir con cambios sin guardar', async () => {
    const { user, router } = renderEditor()
    await sumarYerba(user)

    await user.click(screen.getByRole('link', { name: 'Descartar' }))

    const dialogo = screen.getByRole('dialog', { name: '¿Salir sin guardar los cambios?' })
    await user.click(within(dialogo).getByRole('button', { name: 'Salir y descartar' }))
    await waitFor(() => expect(router.state.location.pathname).toBe('/mis-pedidos/77'))
    expect(pedidos.modificarItems).not.toHaveBeenCalled()
  })

  it('un pedido que ya no se puede modificar muestra por qué', async () => {
    pedidos.obtenerPedido.mockResolvedValue({
      ...BASE,
      estado: 'EN_PREPARACION',
      puede_modificar: false,
      puede_cancelar: false,
    })
    renderEditor()

    expect(await screen.findByText(/Tu pedido ya está en preparación/)).toBeVisible()
    expect(screen.queryByRole('button', { name: 'Guardar cambios' })).toBeNull()
    expect(screen.getByRole('link', { name: 'Volver al pedido' })).toBeVisible()
  })
})

describe('Modificar un pedido: la distribuidora', () => {
  it('usa el catálogo con la lista del comercio del pedido', async () => {
    const { user } = renderEditor({ rol: 'OPERADOR', ruta: '/pedidos/77/modificar' })
    expect(await screen.findByText('Almacén Doña Rosa')).toBeVisible()
    expect(screen.getByText(/Se puede modificar hasta el/)).toBeVisible()

    await user.click(screen.getByRole('button', { name: 'Ver el catálogo' }))
    await screen.findByRole('button', { name: 'Agregar Azúcar 1kg al pedido' })

    expect(clientesApi.obtenerCliente).toHaveBeenCalledWith(5)
    expect(catalogo.listarCatalogo).toHaveBeenCalledWith(expect.objectContaining({ lista: 4 }))
  })
})
