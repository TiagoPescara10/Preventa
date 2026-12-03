import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { createMemoryRouter, Outlet, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as pedidosApi from '../../../api/pedidos'
import { crearQueryClient } from '../../../lib/queryClient'
import { esperarSinViolaciones } from '../../../test/axe'
import type { Pedido, ProximaEntrega } from '../../../types/pedido'
import { AuthContext, type AuthContextValue } from '../../auth/AuthContext'
import { ConfirmacionPage } from '../../pedidos/ConfirmacionPage'
import { claveCarrito, guardarCarrito, type LineaCarrito } from '../almacenamiento'
import { MENSAJE_CANTIDAD } from '../LineaPedido'
import { CarritoPage } from '../CarritoPage'
import { CarritoProvider } from '../CarritoProvider'

vi.mock('../../../api/pedidos', () => ({
  crearPedido: vi.fn(),
  obtenerPedido: vi.fn(),
  obtenerProximaEntrega: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(pedidosApi)
const USUARIO_ID = 1

const YERBA: LineaCarrito = {
  producto: 10,
  codigo: 'YER-1',
  nombre: 'Yerba 1kg',
  presentacion: 'Bulto x10',
  precio: '38500.00',
  cantidad: 2,
}
const ACEITE: LineaCarrito = {
  producto: 20,
  codigo: 'ACE-1',
  nombre: 'Aceite 900ml',
  presentacion: 'Caja x12',
  precio: '20000.00',
  cantidad: 1,
}

const ENTREGA: ProximaEntrega = {
  fecha_entrega: '2026-12-08',
  corte: '2026-12-07T18:00:00-03:00',
  zona: 'Zona Norte',
  monto_minimo: '50000.00',
  pedido_existente: null,
}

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
    {
      producto: 20,
      codigo: 'ACE-1',
      nombre: 'Aceite 900ml',
      presentacion: 'Caja x12',
      cantidad: 1,
      precio_unitario: '20000.00',
      subtotal: '20000.00',
    },
  ],
  historial: [],
  modificaciones: [],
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

function renderCarrito(lineas: LineaCarrito[] = [YERBA, ACEITE], ruta = '/carrito') {
  guardarCarrito(USUARIO_ID, lineas)
  const auth: AuthContextValue = {
    usuario: {
      id: USUARIO_ID,
      email: 'rosa@example.com',
      nombre: 'Rosa',
      rol: 'CLIENTE',
      comercio: { id: 5, nombre_fantasia: 'Almacén Doña Rosa', zona: { id: 1, nombre: 'Norte' } },
    },
    cargando: false,
    motivoSinSesion: 'sin-sesion',
    login: vi.fn(),
    logout: vi.fn(),
    actualizarUsuario: vi.fn(),
  }
  const router = createMemoryRouter(
    [
      {
        element: (
          <CarritoProvider>
            <Outlet />
          </CarritoProvider>
        ),
        children: [
          { path: '/carrito', element: <CarritoPage /> },
          { path: '/carrito/confirmado/:id', element: <ConfirmacionPage /> },
          { path: '/mis-pedidos', element: <p>Pantalla de mis pedidos</p> },
          { path: '/catalogo', element: <p>Pantalla del catálogo</p> },
        ],
      },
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

async function linea(nombre: string) {
  const lista = await screen.findByRole('list', { name: 'Productos del pedido' })
  return within(lista).getByRole('listitem', { name: nombre })
}

const botonConfirmar = () => screen.getByRole('button', { name: /Confirmar pedido|Confirmando/ })

beforeEach(() => {
  vi.clearAllMocks()
  api.obtenerProximaEntrega.mockResolvedValue(ENTREGA)
  api.crearPedido.mockResolvedValue(PEDIDO)
})

afterEach(() => localStorage.clear())

// =================================================================================

describe('carrito', () => {
  it('vacío invita a ir al catálogo y no pide la próxima entrega', async () => {
    renderCarrito([])

    expect(screen.getByText('Tu carrito está vacío')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ir al catálogo' })).toHaveAttribute(
      'href',
      '/catalogo',
    )
    expect(api.obtenerProximaEntrega).not.toHaveBeenCalled()
  })

  it('muestra cada renglón con precio, cantidad y subtotal estimado, y el total', async () => {
    renderCarrito()

    const yerba = await linea('Yerba 1kg')
    expect(yerba).toHaveTextContent('Bulto x10')
    expect(yerba).toHaveTextContent(/\$\s38\.500,00 c\/u/)
    expect(within(yerba).getByLabelText('Cantidad de Yerba 1kg')).toHaveValue('2')
    expect(yerba).toHaveTextContent(/Subtotal estimado\$\s77\.000,00/)
    expect(screen.getByText('Total estimado').nextSibling).toHaveTextContent(/\$\s97\.000,00/)
    expect(screen.getByText(/el total final lo calcula la distribuidora/)).toBeInTheDocument()
  })

  it('+ y − cambian la cantidad y el total; − se deshabilita en 1', async () => {
    const { user } = renderCarrito()
    const aceite = await linea('Aceite 900ml')

    expect(within(aceite).getByRole('button', { name: /Restar/ })).toBeDisabled()
    await user.click(within(aceite).getByRole('button', { name: /Sumar/ }))

    expect(within(aceite).getByLabelText(/Cantidad/)).toHaveValue('2')
    expect(screen.getByText('Total estimado').nextSibling).toHaveTextContent(/\$\s117\.000,00/)
    expect(within(aceite).getByRole('button', { name: /Restar/ })).toBeEnabled()
  })

  it('se puede escribir la cantidad; fuera de 1–999 o no entera marca el error y no deja confirmar', async () => {
    const { user } = renderCarrito()
    const yerba = await linea('Yerba 1kg')
    const input = within(yerba).getByLabelText(/Cantidad/)

    await user.clear(input)
    await user.type(input, '12')
    expect(screen.getByText('Total estimado').nextSibling).toHaveTextContent(/\$\s482\.000,00/)

    for (const malo of ['0', '1000', '2.5', 'abc', '']) {
      await user.clear(input)
      if (malo) await user.type(input, malo)
      expect(input).toHaveAttribute('aria-invalid', 'true')
      expect(within(yerba).getByRole('alert')).toHaveTextContent(MENSAJE_CANTIDAD)
      expect(botonConfirmar()).toBeDisabled()
    }

    await user.clear(input)
    await user.type(input, '999')
    expect(input).toHaveAttribute('aria-invalid', 'false')
    await waitFor(() => expect(botonConfirmar()).toBeEnabled())
  })

  it('quitar saca el renglón; quitar el último deja el carrito vacío', async () => {
    const { user } = renderCarrito([YERBA])

    await user.click(await screen.findByRole('button', { name: 'Quitar Yerba 1kg del pedido' }))

    expect(screen.getByText('Tu carrito está vacío')).toBeInTheDocument()
    expect(localStorage.getItem(claveCarrito(USUARIO_ID))).toBeNull()
  })

  it('avisa la fecha de entrega y hasta cuándo se puede modificar (RN-02)', async () => {
    renderCarrito()

    expect(await screen.findByText(/tu pedido llega el/)).toHaveTextContent(
      'Si confirmás ahora, tu pedido llega el martes, 8 de diciembre.',
    )
    expect(
      screen.getByText(
        'Vas a poder modificarlo o cancelarlo hasta el lunes, 7 de diciembre a las 18:00.',
      ),
    ).toBeInTheDocument()
  })

  it('si la zona no tiene días de reparto muestra el error y permite reintentar', async () => {
    api.obtenerProximaEntrega.mockRejectedValueOnce(
      errorHttp(409, { codigo: 'RN-02', detalle: 'Tu zona no tiene días de reparto.' }),
    )
    const { user } = renderCarrito()

    expect(await screen.findByText('Tu zona no tiene días de reparto.')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText(/tu pedido llega el/)).toBeInTheDocument()
  })
})

describe('pedido mínimo (RN-01)', () => {
  it('debajo del mínimo muestra el faltante y no deja confirmar', async () => {
    api.obtenerProximaEntrega.mockResolvedValue({ ...ENTREGA, monto_minimo: '150000.00' })
    renderCarrito()

    const barra = await screen.findByRole('progressbar', { name: 'Pedido mínimo' })
    expect(barra).toHaveAttribute('aria-valuenow', '97000')
    expect(barra).toHaveAttribute('aria-valuemax', '150000')
    expect(screen.getByText(/Te faltan/)).toHaveTextContent(
      /Te faltan \$\s53\.000,00 para el pedido mínimo de \$\s150\.000,00 de Zona Norte\./,
    )
    expect(botonConfirmar()).toBeDisabled()
    expect(screen.getByText('Todavía no llegás al pedido mínimo.')).toBeInTheDocument()
  })

  it('al llegar justo al mínimo se habilita', async () => {
    api.obtenerProximaEntrega.mockResolvedValue({ ...ENTREGA, monto_minimo: '117000.00' })
    const { user } = renderCarrito()
    const aceite = await linea('Aceite 900ml')
    await screen.findByText(/Te faltan/)
    expect(botonConfirmar()).toBeDisabled()

    await user.click(within(aceite).getByRole('button', { name: /Sumar/ }))

    expect(screen.getByText(/Llegaste al pedido mínimo/)).toBeInTheDocument()
    expect(botonConfirmar()).toBeEnabled()
  })

  it('una zona sin mínimo no muestra la barra', async () => {
    api.obtenerProximaEntrega.mockResolvedValue({ ...ENTREGA, monto_minimo: '0.00' })
    renderCarrito()

    await screen.findByText(/tu pedido llega el/)
    expect(screen.queryByRole('progressbar')).not.toBeInTheDocument()
    expect(botonConfirmar()).toBeEnabled()
  })
})

describe('pedido existente para esa fecha (RN-04)', () => {
  it('avisa antes de confirmar, con link al pedido, y no deja confirmar', async () => {
    api.obtenerProximaEntrega.mockResolvedValue({
      ...ENTREGA,
      pedido_existente: { id: 42, numero: 'A-1042' },
    })
    renderCarrito()

    expect(await screen.findByText('Ya tenés el pedido A-1042 para esa fecha.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Ver el pedido A-1042' })).toHaveAttribute(
      'href',
      '/mis-pedidos/42',
    )
    expect(botonConfirmar()).toBeDisabled()
  })
})

describe('confirmar', () => {
  it('manda solo productos y cantidades, vacía el carrito y muestra la confirmación', async () => {
    const { user, router } = renderCarrito()
    await screen.findByText(/tu pedido llega el/)

    await user.click(botonConfirmar())

    expect(api.crearPedido.mock.calls[0]![0]).toEqual({
      items: [
        { producto: 10, cantidad: 2 },
        { producto: 20, cantidad: 1 },
      ],
    })
    expect(await screen.findByRole('heading', { name: '¡Pedido confirmado!' })).toHaveFocus()
    expect(router.state.location.pathname).toBe('/carrito/confirmado/77')
    expect(localStorage.getItem(claveCarrito(USUARIO_ID))).toBeNull()
    // El pedido ya vino en la respuesta: no se vuelve a pedir.
    expect(api.obtenerPedido).not.toHaveBeenCalled()
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('mientras confirma, el botón queda deshabilitado (sin doble envío)', async () => {
    let resolver: (p: Pedido) => void = () => {}
    api.crearPedido.mockReturnValue(new Promise((r) => (resolver = r)))
    const { user } = renderCarrito()
    await screen.findByText(/tu pedido llega el/)

    await user.click(botonConfirmar())

    expect(botonConfirmar()).toBeDisabled()
    expect(botonConfirmar()).toHaveTextContent('Confirmando…')
    resolver(PEDIDO)
    expect(await screen.findByRole('heading', { name: '¡Pedido confirmado!' })).toBeInTheDocument()
    expect(api.crearPedido).toHaveBeenCalledTimes(1)
  })

  it('RN-06: sin stock suficiente marca la línea del producto y conserva el carrito', async () => {
    api.crearPedido.mockRejectedValue(
      errorHttp(400, {
        codigo: 'RN-06',
        detalle: 'Solo podés pedir hasta 1 bulto de Yerba 1kg.',
        item: 10,
      }),
    )
    const { user } = renderCarrito()
    await screen.findByText(/tu pedido llega el/)

    await user.click(botonConfirmar())

    const yerba = await linea('Yerba 1kg')
    expect(await within(yerba).findByRole('alert')).toHaveTextContent(
      'Solo podés pedir hasta 1 bulto de Yerba 1kg.',
    )
    expect(within(yerba).getByLabelText(/Cantidad/)).toHaveAttribute('aria-invalid', 'true')
    expect(within(await linea('Aceite 900ml')).queryByRole('alert')).not.toBeInTheDocument()
    expect(toast.error).not.toHaveBeenCalled()
    expect(localStorage.getItem(claveCarrito(USUARIO_ID))).toContain('Yerba 1kg')

    // Al corregir la cantidad, el error de la línea desaparece.
    await user.click(within(yerba).getByRole('button', { name: /Restar/ }))
    expect(within(yerba).queryByRole('alert')).not.toBeInTheDocument()
  })

  it('RN-09: un producto no disponible se marca en su línea y se puede quitar', async () => {
    api.crearPedido
      .mockRejectedValueOnce(
        errorHttp(400, {
          codigo: 'RN-09',
          detalle: 'Aceite 900ml ya no está disponible: sacalo del pedido.',
          item: 20,
        }),
      )
      .mockResolvedValueOnce(PEDIDO)
    const { user } = renderCarrito()
    await screen.findByText(/tu pedido llega el/)

    await user.click(botonConfirmar())
    const aceite = await linea('Aceite 900ml')
    expect(await within(aceite).findByRole('alert')).toHaveTextContent('ya no está disponible')

    await user.click(within(aceite).getByRole('button', { name: /Quitar/ }))
    await user.click(botonConfirmar())

    expect(api.crearPedido.mock.calls.at(-1)![0]).toEqual({
      items: [{ producto: 10, cantidad: 2 }],
    })
    expect(await screen.findByRole('heading', { name: '¡Pedido confirmado!' })).toBeInTheDocument()
  })

  it.each([
    [
      'RN-01 sin item',
      errorHttp(400, {
        codigo: 'RN-01',
        detalle: 'El pedido mínimo de Zona Norte es $ 150.000,00.',
      }),
      'El pedido mínimo de Zona Norte es $ 150.000,00.',
    ],
    [
      'RN-04 (409)',
      errorHttp(409, {
        codigo: 'RN-04',
        detalle: 'Ya hay un pedido para el martes 8/12: el A-1042.',
      }),
      'Ya hay un pedido para el martes 8/12: el A-1042.',
    ],
    ['error de red', new AxiosError('Network Error', AxiosError.ERR_NETWORK), /conexión/i],
  ])('%s: el error general va arriba del carrito', async (_caso, error, mensaje) => {
    api.crearPedido.mockRejectedValue(error)
    const { user } = renderCarrito()
    await screen.findByText(/tu pedido llega el/)

    await user.click(botonConfirmar())

    const alertas = await screen.findAllByRole('alert')
    expect(alertas[0]).toHaveTextContent(mensaje)
    expect(await linea('Yerba 1kg')).toBeInTheDocument()
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('tras un RN-04 vuelve a pedir la próxima entrega y muestra el aviso', async () => {
    api.crearPedido.mockRejectedValue(
      errorHttp(409, {
        codigo: 'RN-04',
        detalle: 'Ya hay un pedido para el martes 8/12: el A-1042.',
      }),
    )
    const { user } = renderCarrito()
    await screen.findByText(/tu pedido llega el/)
    api.obtenerProximaEntrega.mockResolvedValue({
      ...ENTREGA,
      pedido_existente: { id: 42, numero: 'A-1042' },
    })

    await user.click(botonConfirmar())

    expect(await screen.findByText('Ya tenés el pedido A-1042 para esa fecha.')).toBeInTheDocument()
    expect(botonConfirmar()).toBeDisabled()
  })
})

describe('accesibilidad del carrito (axe-core)', () => {
  it('con productos, con una cantidad inválida y vacío', async () => {
    const { user } = renderCarrito()
    const yerba = await linea('Yerba 1kg')
    await esperarSinViolaciones()

    const cantidad = within(yerba).getByRole('textbox', { name: /Cantidad/ })
    await user.clear(cantidad)
    await user.type(cantidad, 'abc')
    await user.tab()
    await within(yerba).findByRole('alert')
    await esperarSinViolaciones()

    await user.click(within(yerba).getByRole('button', { name: /Quitar/ }))
    await user.click(within(await linea('Aceite 900ml')).getByRole('button', { name: /Quitar/ }))
    await screen.findByText('Tu carrito está vacío')
    await esperarSinViolaciones()
  })
})
