import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as pedidosApi from '../../../api/pedidos'
import * as zonasApi from '../../../api/zonas'
import { crearQueryClient } from '../../../lib/queryClient'
import { esperarSinViolaciones } from '../../../test/axe'
import type { Paginado } from '../../../types/api'
import type { Panel, PedidoResumen } from '../../../types/pedido'
import type { Zona } from '../../../types/zona'
import { errorHttp, PEDIDO, resumen } from '../../pedidos/__tests__/datos'
import { PanelPage } from '../PanelPage'

vi.mock('../../../api/pedidos', async (original) => ({
  // pedidosQueNoPuedenCambiar es la real: interpreta el 409 del masivo.
  ...(await original<typeof import('../../../api/pedidos')>()),
  listarPedidos: vi.fn(),
  obtenerPanel: vi.fn(),
  cambiarEstado: vi.fn(),
  cambiarEstadoMasivo: vi.fn(),
}))
vi.mock('../../../api/zonas', () => ({ listarZonas: vi.fn() }))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(pedidosApi)

const ZONAS = [
  { id: 1, nombre: 'Norte', activo: true },
  { id: 2, nombre: 'Sur', activo: true },
] as Zona[]

const PANEL: Panel = {
  fecha: '2026-12-08',
  zona: null,
  estado: null,
  cantidad_pedidos: 3,
  monto_total: '291000.50',
  bultos: 17,
  por_estado: {
    CONFIRMADO: 2,
    EN_PREPARACION: 1,
    DESPACHADO: 1,
    ENTREGADO: 0,
    NO_ENTREGADO: 0,
    CANCELADO: 1,
  },
  clientes_sin_pedido: [
    {
      id: 9,
      nombre_fantasia: 'Kiosco Pepe',
      razon_social: 'José Pérez',
      telefono: '0351 452-1234',
      zona: 'Norte',
    },
  ],
}

const CONFIRMADO_1 = resumen(1, { comercio: 'Almacén Doña Rosa', zona: 'Norte' })
const CONFIRMADO_2 = resumen(2, { comercio: 'Despensa Mitre', zona: 'Sur', total: '120000.00' })
const EN_PREPARACION = resumen(3, { estado: 'EN_PREPARACION' })
const DESPACHADO = resumen(4, { estado: 'DESPACHADO' })
const ENTREGADO = resumen(5, { estado: 'ENTREGADO' })

function pagina(results: PedidoResumen[]): Paginado<PedidoResumen> {
  return { count: results.length, next: null, previous: null, results }
}

function renderPanel(ruta = '/panel') {
  const router = createMemoryRouter(
    [
      { path: '/panel', element: <PanelPage /> },
      { path: '/panel/consolidado', element: <p>Pantalla del consolidado</p> },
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

const tabla = () => screen.findByRole('table', { name: 'Pedidos del reparto' })
const fila = (numero: string) => screen.getByRole('row', { name: `Pedido ${numero}` })
const chips = () => screen.getByRole('group', { name: 'Filtrar por estado' })
const ultimoPanel = () => api.obtenerPanel.mock.calls.at(-1)![0]
const ultimoListado = () => api.listarPedidos.mock.calls.at(-1)![0]

beforeEach(() => {
  vi.clearAllMocks()
  api.obtenerPanel.mockResolvedValue(PANEL)
  api.listarPedidos.mockResolvedValue(
    pagina([CONFIRMADO_1, CONFIRMADO_2, EN_PREPARACION, DESPACHADO, ENTREGADO]),
  )
  api.cambiarEstado.mockResolvedValue(PEDIDO)
  api.cambiarEstadoMasivo.mockResolvedValue([])
  vi.mocked(zonasApi.listarZonas).mockResolvedValue(ZONAS)
})

describe('Panel: fecha e indicadores', () => {
  it('sin fecha en la URL muestra el próximo reparto que devuelve el backend', async () => {
    renderPanel()

    expect(
      await screen.findByRole('heading', { name: 'Reparto del martes 8/12' }),
    ).toBeInTheDocument()
    expect(api.obtenerPanel).toHaveBeenCalledWith({})
    expect(screen.getByLabelText('Fecha de entrega')).toHaveValue('2026-12-08')
  })

  it('la tabla es el listado de esa fecha (desde y hasta iguales)', async () => {
    renderPanel()
    await tabla()

    expect(ultimoListado()).toEqual({
      fecha_desde: '2026-12-08',
      fecha_hasta: '2026-12-08',
      zona: undefined,
      estado: undefined,
      page: 1,
      page_size: 50,
    })
  })

  it('muestra pedidos, monto total y bultos', async () => {
    renderPanel()
    await tabla()

    const indicadores = screen.getByRole('region', { name: 'Indicadores' })
    expect(within(indicadores).getByText('Pedidos').nextSibling).toHaveTextContent('3')
    expect(within(indicadores).getByText('Monto total').nextSibling).toHaveTextContent(
      /\$\s291\.000,50/,
    )
    expect(within(indicadores).getByText('Bultos a preparar').nextSibling).toHaveTextContent('17')
    expect(indicadores).toHaveTextContent('Sin contar cancelados ni no entregados')
  })

  it('muestra la cantidad por estado en los chips, con el total en «Todos»', async () => {
    renderPanel()
    await tabla()

    const nombres = within(chips())
      .getAllByRole('button')
      .map((b) => b.textContent)
    expect(nombres).toEqual([
      'Todos 5',
      'Confirmado 2',
      'En preparación 1',
      'Despachado 1',
      'Entregado 0',
      'No entregado 0',
      'Cancelado 1',
    ])
    expect(within(chips()).getByRole('button', { name: 'Todos 5' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })

  it('si el panel falla, muestra el error y permite reintentar', async () => {
    // Un 403 no se reintenta solo (un 5xx sí, con espera).
    api.obtenerPanel.mockRejectedValueOnce(errorHttp(403))
    const { user } = renderPanel()

    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('No tenés permiso para realizar esta acción.')
    await user.click(within(alerta).getByRole('button', { name: 'Reintentar' }))

    expect(await screen.findByRole('heading', { name: 'Reparto del martes 8/12' })).toBeVisible()
  })
})

describe('Panel: filtros en la URL', () => {
  it('lee fecha, zona y estado de la URL y los manda al panel y a la tabla', async () => {
    renderPanel('/panel?fecha=2026-12-11&zona=2&estado=DESPACHADO')
    await tabla()

    expect(ultimoPanel()).toEqual({ fecha: '2026-12-11', zona: 2, estado: 'DESPACHADO' })
    expect(ultimoListado()).toMatchObject({
      fecha_desde: '2026-12-11',
      fecha_hasta: '2026-12-11',
      zona: 2,
      estado: 'DESPACHADO',
    })
    expect(screen.getByRole('heading', { name: 'Reparto del viernes 11/12' })).toBeVisible()
    expect(screen.getByLabelText('Zona')).toHaveValue('2')
    expect(within(chips()).getByRole('button', { name: 'Despachado 1' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })

  it('ignora valores inválidos de la URL', async () => {
    renderPanel('/panel?fecha=2026-02-30&zona=norte&estado=PERDIDO')
    await tabla()

    expect(api.obtenerPanel).toHaveBeenCalledWith({})
  })

  it('elegir una zona la guarda en la URL y vuelve a pedir', async () => {
    const { user, url } = renderPanel()
    await tabla()
    await screen.findByRole('option', { name: 'Sur' })

    await user.selectOptions(screen.getByLabelText('Zona'), 'Sur')

    expect(url().get('zona')).toBe('2')
    await waitFor(() => expect(ultimoPanel()).toEqual({ zona: 2 }))
    await user.selectOptions(screen.getByLabelText('Zona'), 'Todas')
    expect(url().has('zona')).toBe(false)
  })

  it('un chip de estado filtra la tabla y se guarda en la URL; «Todos» lo saca', async () => {
    const { user, url } = renderPanel()
    await tabla()

    await user.click(within(chips()).getByRole('button', { name: 'En preparación 1' }))

    expect(url().get('estado')).toBe('EN_PREPARACION')
    await waitFor(() => expect(ultimoListado()).toMatchObject({ estado: 'EN_PREPARACION' }))
    await user.click(within(chips()).getByRole('button', { name: 'Todos 5' }))
    expect(url().has('estado')).toBe(false)
  })

  it('cambiar la fecha la guarda en la URL; «Ir al próximo reparto» la saca', async () => {
    const { user, url } = renderPanel()
    await tabla()
    expect(screen.queryByRole('button', { name: 'Ir al próximo reparto' })).toBeNull()

    fireEvent.change(screen.getByLabelText('Fecha de entrega'), {
      target: { value: '2026-12-11' },
    })

    expect(url().get('fecha')).toBe('2026-12-11')
    await user.click(screen.getByRole('button', { name: 'Ir al próximo reparto' }))
    expect(url().has('fecha')).toBe(false)
  })

  it('el enlace al consolidado lleva la fecha y la zona', async () => {
    renderPanel('/panel?zona=2')
    await tabla()

    expect(screen.getByRole('link', { name: 'Consolidado' })).toHaveAttribute(
      'href',
      '/panel/consolidado?fecha=2026-12-08&zona=2',
    )
  })
})

describe('Panel: tabla y acciones por fila', () => {
  it('cada fila tiene número (enlace al detalle), comercio, zona, estado y total', async () => {
    renderPanel()
    await tabla()

    const rosa = fila('A-1001')
    expect(within(rosa).getByRole('link', { name: 'A-1001' })).toHaveAttribute('href', '/pedidos/1')
    expect(rosa).toHaveTextContent('Almacén Doña Rosa')
    expect(rosa).toHaveTextContent('Norte')
    expect(rosa).toHaveTextContent('Confirmado')
    expect(rosa).toHaveTextContent(/\$\s97\.000,00/)
  })

  it('cada fila ofrece el siguiente paso de su estado', async () => {
    renderPanel()
    await tabla()

    const botones = (numero: string) =>
      within(fila(numero))
        .queryAllByRole('button')
        .map((b) => b.textContent)
    expect(botones('A-1001')).toEqual(['Pasar a preparación'])
    expect(botones('A-1003')).toEqual(['Despachar'])
    expect(botones('A-1004')).toEqual(['Marcar entregado', 'No entregado'])
    expect(botones('A-1005')).toEqual([])
  })

  it('un paso hacia adelante se aplica al tocarlo y refresca panel y tabla', async () => {
    const { user } = renderPanel()
    await tabla()
    const panelAntes = api.obtenerPanel.mock.calls.length
    const tablaAntes = api.listarPedidos.mock.calls.length

    api.cambiarEstado.mockResolvedValueOnce({ ...PEDIDO, id: 1, estado: 'EN_PREPARACION' })
    await user.click(screen.getByRole('button', { name: 'Pasar a preparación: A-1001' }))

    expect(api.cambiarEstado).toHaveBeenCalledWith(1, 'EN_PREPARACION', '')
    await waitFor(() => expect(toast.success).toHaveBeenCalled())
    expect(vi.mocked(toast.success).mock.calls[0]![0]).toBe('A-1001 pasó a «En preparación»')
    await waitFor(() => {
      expect(api.obtenerPanel.mock.calls.length).toBeGreaterThan(panelAntes)
      expect(api.listarPedidos.mock.calls.length).toBeGreaterThan(tablaAntes)
    })
  })

  it('«No entregado» pide confirmación y manda el motivo', async () => {
    const { user } = renderPanel()
    await tabla()

    await user.click(screen.getByRole('button', { name: 'No entregado: A-1004' }))
    const dialogo = screen.getByRole('dialog', { name: '¿Marcar A-1004 como no entregado?' })
    expect(dialogo).toHaveTextContent('El stock de sus productos vuelve al depósito')
    expect(api.cambiarEstado).not.toHaveBeenCalled()
    await user.type(within(dialogo).getByLabelText('Motivo (opcional)'), 'Local cerrado')
    await user.click(within(dialogo).getByRole('button', { name: 'Marcar no entregado' }))

    expect(api.cambiarEstado).toHaveBeenCalledWith(4, 'NO_ENTREGADO', 'Local cerrado')
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
  })

  it('si el cambio de una fila falla, avisa con el mensaje del backend', async () => {
    api.cambiarEstado.mockRejectedValueOnce(
      errorHttp(409, {
        codigo: 'RN-10',
        detalle: 'El pedido A-1001 ya está «En preparación».',
        estado_actual: 'EN_PREPARACION',
        permitidos: ['DESPACHADO', 'CANCELADO'],
      }),
    )
    const { user } = renderPanel()
    await tabla()

    await user.click(screen.getByRole('button', { name: 'Pasar a preparación: A-1001' }))

    await waitFor(() =>
      expect(toast.error).toHaveBeenCalledWith(
        'El pedido A-1001 ya está «En preparación».',
        expect.anything(),
      ),
    )
  })
})

describe('Panel: acciones en lote', () => {
  async function seleccionar(user: ReturnType<typeof userEvent.setup>, ...numeros: string[]) {
    for (const numero of numeros) {
      await user.click(screen.getByRole('checkbox', { name: `Seleccionar ${numero}` }))
    }
  }

  it('sin selección no hay acciones en lote', async () => {
    renderPanel()
    await tabla()

    expect(screen.queryByRole('region', { name: 'Acciones en lote' })).toBeNull()
  })

  it('ofrece solo los pasos que le sirven a algún seleccionado', async () => {
    const { user } = renderPanel()
    await tabla()

    await seleccionar(user, 'A-1001', 'A-1004')

    const lote = screen.getByRole('region', { name: 'Acciones en lote' })
    expect(lote).toHaveTextContent('2 seleccionados')
    expect(
      within(lote)
        .getAllByRole('button')
        .map((b) => b.textContent),
    ).toEqual(['Pasar a preparación', 'Marcar entregado', 'No entregado', 'Quitar selección'])
  })

  it('pide confirmación y cambia todos los seleccionados a la vez', async () => {
    const { user } = renderPanel()
    await tabla()
    await seleccionar(user, 'A-1001', 'A-1002')
    const panelAntes = api.obtenerPanel.mock.calls.length

    const lote = screen.getByRole('region', { name: 'Acciones en lote' })
    await user.click(within(lote).getByRole('button', { name: 'Pasar a preparación' }))
    const dialogo = screen.getByRole('dialog', { name: '¿Pasar 2 pedidos a «En preparación»?' })
    expect(dialogo).toHaveTextContent('A-1001, A-1002')
    expect(api.cambiarEstadoMasivo).not.toHaveBeenCalled()
    await user.click(within(dialogo).getByRole('button', { name: 'Pasar a preparación' }))

    expect(api.cambiarEstadoMasivo).toHaveBeenCalledWith([1, 2], 'EN_PREPARACION')
    await waitFor(() =>
      expect(toast.success).toHaveBeenCalledWith(
        '2 pedidos pasaron a «En preparación»',
        expect.anything(),
      ),
    )
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(screen.getByRole('checkbox', { name: 'Seleccionar A-1001' })).not.toBeChecked()
    await waitFor(() => expect(api.obtenerPanel.mock.calls.length).toBeGreaterThan(panelAntes))
  })

  it('la casilla del encabezado selecciona y deselecciona toda la página', async () => {
    const { user } = renderPanel()
    await tabla()
    const todos = screen.getByRole('checkbox', {
      name: 'Seleccionar todos los pedidos de la página',
    })

    await user.click(todos)
    expect(screen.getByRole('region', { name: 'Acciones en lote' })).toHaveTextContent(
      '5 seleccionados',
    )
    await user.click(todos)
    expect(screen.queryByRole('region', { name: 'Acciones en lote' })).toBeNull()
  })

  it('si el masivo da 409, marca en la tabla los que no pudieron con su estado actual', async () => {
    api.cambiarEstadoMasivo.mockRejectedValueOnce(
      errorHttp(409, {
        codigo: 'RN-10',
        detalle:
          '1 pedido no puede pasar a «Despachado»: A-1001 («Confirmado»). Sacalo de la ' +
          'selección para cambiar los demás. No se cambió ninguno.',
        pedidos: [
          {
            id: 1,
            numero: 'A-1001',
            estado_actual: 'CONFIRMADO',
            permitidos: ['EN_PREPARACION', 'CANCELADO'],
          },
        ],
      }),
    )
    const { user } = renderPanel()
    await tabla()
    await seleccionar(user, 'A-1001', 'A-1003')

    const lote = screen.getByRole('region', { name: 'Acciones en lote' })
    await user.click(within(lote).getByRole('button', { name: 'Despachar' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Despachar' }))

    const aviso = await screen.findByRole('alert')
    expect(aviso).toHaveTextContent('No se cambió ninguno')
    expect(screen.queryByRole('dialog')).toBeNull()
    expect(fila('A-1001')).toHaveAccessibleDescription(
      'No puede pasar a «Despachado»: está «Confirmado»',
    )
    expect(fila('A-1003')).not.toHaveAccessibleDescription()

    await user.click(
      within(aviso).getByRole('button', { name: 'Quitar de la selección los que no pueden' }),
    )
    expect(screen.getByRole('checkbox', { name: 'Seleccionar A-1001' })).not.toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Seleccionar A-1003' })).toBeChecked()
    expect(fila('A-1001')).not.toHaveAccessibleDescription()
  })

  it('otro error del masivo se muestra dentro del diálogo', async () => {
    api.cambiarEstadoMasivo.mockRejectedValueOnce(errorHttp(500))
    const { user } = renderPanel()
    await tabla()
    await seleccionar(user, 'A-1001')

    const lote = screen.getByRole('region', { name: 'Acciones en lote' })
    await user.click(within(lote).getByRole('button', { name: 'Pasar a preparación' }))
    const dialogo = screen.getByRole('dialog')
    await user.click(within(dialogo).getByRole('button', { name: 'Pasar a preparación' }))

    expect(await within(dialogo).findByRole('alert')).toHaveTextContent(
      'Ocurrió un error en el servidor',
    )
  })
})

describe('Panel: comercios sin pedido', () => {
  it('lista los que todavía no pidieron con un enlace para llamarlos', async () => {
    renderPanel()
    await tabla()

    const lista = screen.getByRole('list', { name: 'Comercios sin pedido' })
    expect(lista).toHaveTextContent('Kiosco Pepe')
    expect(
      within(lista).getByRole('link', { name: '0351 452-1234: llamar a Kiosco Pepe' }),
    ).toHaveAttribute('href', 'tel:03514521234')
    expect(screen.getByRole('heading', { name: 'Todavía no pidieron (1)' })).toBeVisible()
  })

  it('si todos pidieron, lo dice', async () => {
    api.obtenerPanel.mockResolvedValue({ ...PANEL, clientes_sin_pedido: [] })
    renderPanel()
    await tabla()

    expect(
      screen.getByText('Todos los comercios activos ya pidieron para este reparto.'),
    ).toBeVisible()
  })
})

describe('accesibilidad del panel (axe-core)', () => {
  it('tabla, selección en lote y diálogo de confirmación', async () => {
    const { user } = renderPanel()
    await tabla()
    await esperarSinViolaciones()

    await user.click(screen.getByRole('checkbox', { name: 'Seleccionar A-1001' }))
    await user.click(screen.getByRole('checkbox', { name: 'Seleccionar A-1002' }))
    await esperarSinViolaciones()

    const lote = screen.getByRole('region', { name: 'Acciones en lote' })
    await user.click(within(lote).getByRole('button', { name: 'Pasar a preparación' }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    await esperarSinViolaciones()
  })
})
