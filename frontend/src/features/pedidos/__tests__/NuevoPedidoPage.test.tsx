import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { act } from 'react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as catalogoApi from '../../../api/catalogo'
import * as clientesApi from '../../../api/clientes'
import * as pedidosApi from '../../../api/pedidos'
import { crearQueryClient } from '../../../lib/queryClient'
import type { ItemCatalogo } from '../../../types/catalogo'
import type { Cliente } from '../../../types/cliente'
import type { ProximaEntrega } from '../../../types/pedido'
import type { Rol } from '../../../types/usuario'
import { AuthContext, type AuthContextValue } from '../../auth/AuthContext'
import { ConfirmacionPage } from '../ConfirmacionPage'
import { NuevoPedidoPage } from '../NuevoPedidoPage'
import { errorHttp, PEDIDO } from './datos'

vi.mock('../../../api/pedidos', () => ({
  crearPedido: vi.fn(),
  listarPedidos: vi.fn(),
  obtenerPedido: vi.fn(),
  obtenerProximaEntrega: vi.fn(),
}))
vi.mock('../../../api/catalogo', () => ({
  listarCatalogo: vi.fn(),
  listarCategoriasCatalogo: vi.fn(),
  listarListasCatalogo: vi.fn(),
}))
vi.mock('../../../api/clientes', () => ({
  listarClientes: vi.fn(),
  obtenerCliente: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const pedidos = vi.mocked(pedidosApi)
const catalogo = vi.mocked(catalogoApi)
const clientes = vi.mocked(clientesApi)

function cliente(id: number, nombre: string, lista: { id: number; nombre: string }): Cliente {
  return {
    id,
    razon_social: `${nombre} SRL`,
    nombre_fantasia: nombre,
    cuit: '20-12345678-6',
    direccion: 'San Martín 100',
    localidad: 'Villa María',
    telefono: '0353 452-1234',
    zona: { id: 1, nombre: 'Zona Prueba' },
    lista_precios: lista,
    activo: true,
    creado_en: '2026-01-01T00:00:00Z',
    actualizado_en: '2026-01-01T00:00:00Z',
  }
}

const PRUEBA = cliente(9, 'Almacén Prueba', { id: 3, nombre: 'General' })
const ROSA = cliente(10, 'Almacén Doña Rosa', { id: 4, nombre: 'Mayorista' })

function item(id: number, nombre: string, precio: string): ItemCatalogo {
  return {
    id,
    codigo: `P-${id}`,
    nombre,
    presentacion: 'Bulto x10',
    categoria: { id: 1, nombre: 'Almacén' },
    precio,
    hay_stock: true,
    stock_disponible: 30,
  }
}
const YERBA = item(10, 'Yerba 1kg', '38500.00')
const ACEITE = item(20, 'Aceite 900ml', '20000.00')

const ENTREGA: ProximaEntrega = {
  fecha_entrega: '2026-12-08',
  corte: '2026-12-07T18:00:00-03:00',
  zona: 'Zona Prueba',
  monto_minimo: '50000.00',
  pedido_existente: null,
}

function renderNuevo(rol: Rol = 'OPERADOR') {
  const auth: AuthContextValue = {
    usuario: { id: 1, email: 'op@example.com', nombre: 'Ana', rol, comercio: null },
    cargando: false,
    motivoSinSesion: 'sin-sesion',
    login: vi.fn(),
    logout: vi.fn(),
    actualizarUsuario: vi.fn(),
  }
  const router = createMemoryRouter(
    [
      { path: '/pedidos/nuevo', element: <NuevoPedidoPage /> },
      {
        path: '/pedidos/nuevo/confirmado/:id',
        element: <ConfirmacionPage perspectiva="distribuidora" />,
      },
      { path: '/pedidos/:id', element: <p>Detalle para la distribuidora</p> },
      { path: '/panel', element: <p>Pantalla del panel</p> },
    ],
    { initialEntries: ['/pedidos/nuevo'] },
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

async function elegirCliente(user: Usuario, nombre = 'Almacén Prueba · Zona Prueba') {
  const select = await screen.findByLabelText('Comercio')
  await waitFor(() =>
    expect(within(select).getByRole('option', { name: nombre })).toBeInTheDocument(),
  )
  await user.selectOptions(select, nombre)
  await user.click(screen.getByRole('button', { name: 'Continuar' }))
  await screen.findByText('Pedido para')
}

async function agregar(user: Usuario, nombre: string) {
  const tarjeta = await screen.findByRole('article', { name: nombre })
  await user.click(within(tarjeta).getByRole('button', { name: /Agregar/ }))
}

async function irARevisar(user: Usuario) {
  await user.click(screen.getByRole('button', { name: 'Revisar pedido' }))
  await screen.findByText(/el pedido llega el/)
}

const confirmar = () => screen.getByRole('button', { name: /Confirmar pedido|Confirmando/ })

beforeEach(() => {
  vi.clearAllMocks()
  clientes.listarClientes.mockResolvedValue({
    count: 2,
    next: null,
    previous: null,
    results: [PRUEBA, ROSA],
  })
  clientes.obtenerCliente.mockImplementation(async (id) => (id === ROSA.id ? ROSA : PRUEBA))
  catalogo.listarCatalogo.mockResolvedValue({
    count: 2,
    next: null,
    previous: null,
    results: [YERBA, ACEITE],
  })
  catalogo.listarCategoriasCatalogo.mockResolvedValue([])
  pedidos.obtenerProximaEntrega.mockResolvedValue(ENTREGA)
  pedidos.crearPedido.mockResolvedValue({ ...PEDIDO, comercio: 'Almacén Prueba' })
  pedidos.obtenerPedido.mockResolvedValue({ ...PEDIDO, comercio: 'Almacén Prueba' })
})

afterEach(() => localStorage.clear())

// =================================================================================

describe('paso 1: elegir el cliente', () => {
  it('ofrece solo comercios activos y pide elegir uno antes de seguir', async () => {
    const { user } = renderNuevo()

    await user.click(await screen.findByRole('button', { name: 'Continuar' }))

    expect(screen.getByText('Elegí el cliente del pedido.')).toBeInTheDocument()
    expect(screen.getByLabelText('Comercio')).toHaveAttribute('aria-invalid', 'true')
    expect(clientes.listarClientes).toHaveBeenCalledWith({ activo: true })
    expect(screen.getByRole('list', { name: 'Pasos del pedido' })).toHaveTextContent('1. Cliente')
  })

  it('al elegirlo muestra su zona y su lista, y el catálogo con esa lista', async () => {
    const { user } = renderNuevo()

    await elegirCliente(user)

    expect(screen.getByText('Almacén Prueba', { selector: 'p' })).toBeInTheDocument()
    expect(screen.getByText('Zona Prueba · Lista General')).toBeInTheDocument()
    await screen.findByRole('article', { name: 'Yerba 1kg' })
    expect(catalogo.listarCatalogo).toHaveBeenCalledWith({ lista: 3, page: 1 })
    expect(clientes.obtenerCliente).toHaveBeenCalledWith(9)
  })
})

describe('paso 2 y 3: armar y confirmar', () => {
  it('agrega productos, revisa con la entrega del cliente y confirma a su nombre', async () => {
    const { user, router } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')
    await agregar(user, 'Yerba 1kg')

    expect(screen.getByText('1 producto')).toBeInTheDocument()
    await irARevisar(user)

    expect(pedidos.obtenerProximaEntrega).toHaveBeenCalledWith(9)
    expect(screen.getByText(/el pedido llega el/)).toHaveTextContent(
      'Si lo confirmás ahora, el pedido llega el martes, 8 de diciembre.',
    )
    expect(
      screen.getByText(
        'Se va a poder modificar o cancelar hasta el lunes, 7 de diciembre a las 18:00.',
      ),
    ).toBeInTheDocument()
    expect(screen.getByText(/Llega al pedido mínimo/)).toBeInTheDocument()

    await user.click(confirmar())

    expect(pedidos.crearPedido.mock.calls[0]![0]).toEqual({
      cliente: 9,
      items: [{ producto: 10, cantidad: 2 }],
    })
    expect(await screen.findByRole('heading', { name: '¡Pedido confirmado!' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/pedidos/nuevo/confirmado/77')
    expect(screen.getByText('Para Almacén Prueba')).toBeInTheDocument()
    expect(screen.getByText(/Se puede modificar o cancelar hasta/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver el pedido' })).toHaveAttribute(
      'href',
      '/pedidos/77',
    )
    expect(screen.getByRole('link', { name: 'Cargar otro pedido' })).toHaveAttribute(
      'href',
      '/pedidos/nuevo',
    )
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('debajo del mínimo del cliente muestra el faltante y no deja confirmar', async () => {
    pedidos.obtenerProximaEntrega.mockResolvedValue({ ...ENTREGA, monto_minimo: '150000.00' })
    const { user } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')
    await irARevisar(user)

    expect(screen.getByText(/Faltan/)).toHaveTextContent(
      /Faltan \$\s111\.500,00 para el pedido mínimo de \$\s150\.000,00 de Zona Prueba\./,
    )
    expect(confirmar()).toBeDisabled()
    expect(screen.getByText('Todavía no llega al pedido mínimo.')).toBeInTheDocument()
  })

  it('RN-04: avisa el pedido que el cliente ya tiene, con link a su detalle', async () => {
    pedidos.obtenerProximaEntrega.mockResolvedValue({
      ...ENTREGA,
      pedido_existente: { id: 42, numero: 'A-1042' },
    })
    const { user } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')
    await irARevisar(user)

    expect(
      screen.getByText('Almacén Prueba ya tiene el pedido A-1042 para esa fecha.'),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver el pedido A-1042' })).toHaveAttribute(
      'href',
      '/pedidos/42',
    )
    expect(confirmar()).toBeDisabled()
    expect(screen.getByText('El cliente ya tiene un pedido para esta entrega.')).toBeInTheDocument()
  })

  it('RN-06: el error de stock se marca en la línea del producto', async () => {
    pedidos.crearPedido.mockRejectedValue(
      errorHttp(400, {
        codigo: 'RN-06',
        detalle: 'Solo podés pedir hasta 1 bulto de Yerba 1kg.',
        item: 10,
      }),
    )
    const { user } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')
    await agregar(user, 'Yerba 1kg')
    await irARevisar(user)

    await user.click(confirmar())

    const linea = within(screen.getByRole('list', { name: 'Productos del pedido' })).getByRole(
      'listitem',
      { name: 'Yerba 1kg' },
    )
    expect(await within(linea).findByRole('alert')).toHaveTextContent('Solo podés pedir hasta 1')
  })

  it('se puede volver a agregar productos sin perder los cargados', async () => {
    const { user } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')
    await irARevisar(user)

    await user.click(screen.getByRole('button', { name: /Seguir agregando productos/ }))
    await agregar(user, 'Aceite 900ml')

    expect(screen.getByText('2 productos', { selector: 'span' })).toBeInTheDocument()
  })

  it('el carrito no se guarda ni toca el del cliente (localStorage queda vacío)', async () => {
    const { user } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')

    expect(localStorage.length).toBe(0)
  })
})

describe('cambiar de cliente', () => {
  it('sin productos cambia directo', async () => {
    const { user } = renderNuevo()
    await elegirCliente(user)

    await user.click(screen.getByRole('button', { name: 'Cambiar cliente' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByLabelText('Comercio')).toBeInTheDocument()
  })

  it('con productos avisa antes; cancelar los conserva y confirmar vacía el pedido', async () => {
    const { user } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')

    await user.click(screen.getByRole('button', { name: 'Cambiar cliente' }))
    const dialogo = screen.getByRole('dialog', { name: '¿Cambiar de cliente?' })
    expect(dialogo).toHaveTextContent('El pedido tiene 1 producto para Almacén Prueba.')
    await user.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))
    expect(screen.getByText('1 producto')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Cambiar cliente' }))
    await user.click(screen.getByRole('button', { name: 'Vaciar y cambiar' }))

    await elegirCliente(user, 'Almacén Doña Rosa · Zona Prueba')
    expect(screen.getByText('Zona Prueba · Lista Mayorista')).toBeInTheDocument()
    await screen.findByRole('article', { name: 'Yerba 1kg' })
    expect(catalogo.listarCatalogo).toHaveBeenLastCalledWith({ lista: 4, page: 1 })
    expect(screen.queryByRole('button', { name: 'Revisar pedido' })).not.toBeInTheDocument()
  })
})

describe('salir con productos cargados', () => {
  it('avisa antes de ir a otra pantalla; cancelar se queda y "Salir" descarta', async () => {
    const { user, router } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')

    await act(() => router.navigate('/panel'))
    const dialogo = await screen.findByRole('dialog', { name: '¿Salir sin confirmar el pedido?' })
    expect(dialogo).toHaveTextContent('El pedido para Almacén Prueba tiene 1 producto')
    await user.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))
    expect(router.state.location.pathname).toBe('/pedidos/nuevo')

    await act(() => router.navigate('/panel'))
    await user.click(await screen.findByRole('button', { name: 'Salir y descartar' }))
    expect(await screen.findByText('Pantalla del panel')).toBeInTheDocument()
  })

  it('sin productos sale sin preguntar', async () => {
    const { user, router } = renderNuevo()
    await elegirCliente(user)

    await act(() => router.navigate('/panel'))

    expect(await screen.findByText('Pantalla del panel')).toBeInTheDocument()
  })

  it('al cerrar la pestaña con productos el navegador pide confirmación', async () => {
    const { user } = renderNuevo()
    await elegirCliente(user)
    await agregar(user, 'Yerba 1kg')

    const evento = new Event('beforeunload', { cancelable: true })
    window.dispatchEvent(evento)

    expect(evento.defaultPrevented).toBe(true)
  })
})

describe('errores', () => {
  it('si no se puede cargar el cliente, permite reintentar o elegir otro', async () => {
    clientes.obtenerCliente.mockRejectedValueOnce(errorHttp(404, { detail: 'No encontrado.' }))
    const { user } = renderNuevo()
    const select = await screen.findByLabelText('Comercio')
    await waitFor(() => expect(within(select).getAllByRole('option')).toHaveLength(3))
    await user.selectOptions(select, 'Almacén Prueba · Zona Prueba')
    await user.click(screen.getByRole('button', { name: 'Continuar' }))

    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('No encontramos lo que buscabas.')
    await user.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('Pedido para')).toBeInTheDocument()
  })
})
