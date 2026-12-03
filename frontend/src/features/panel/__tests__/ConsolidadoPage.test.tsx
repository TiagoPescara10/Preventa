import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import * as pedidosApi from '../../../api/pedidos'
import * as zonasApi from '../../../api/zonas'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Consolidado, FilaConsolidado } from '../../../types/pedido'
import type { Zona } from '../../../types/zona'
import { ConsolidadoPage } from '../ConsolidadoPage'
import { agruparPorCategoria } from '../consolidado'

vi.mock('../../../api/pedidos', () => ({ obtenerConsolidado: vi.fn() }))
vi.mock('../../../api/zonas', () => ({ listarZonas: vi.fn() }))

const api = vi.mocked(pedidosApi)

function fila(
  producto: number,
  nombre: string,
  categoria: string,
  bultos: number,
): FilaConsolidado {
  return {
    producto,
    codigo: `P-${producto}`,
    nombre,
    presentacion: 'Bulto x10',
    categoria,
    bultos,
  }
}

const CONSOLIDADO: Consolidado = {
  fecha: '2026-12-08',
  zona: null,
  cantidad_pedidos: 5,
  total_bultos: 21,
  zonas: [
    {
      zona: { id: 1, nombre: 'Zona Norte' },
      cantidad_pedidos: 3,
      total_bultos: 15,
      filas: [
        fila(10, 'Aceite 900ml', 'Almacén', 4),
        fila(11, 'Yerba 1kg', 'Almacén', 6),
        fila(20, 'Agua 2L', 'Bebidas', 5),
      ],
    },
    {
      zona: { id: 2, nombre: 'Zona Sur' },
      cantidad_pedidos: 2,
      total_bultos: 6,
      filas: [fila(11, 'Yerba 1kg', 'Almacén', 6)],
    },
  ],
}

function renderConsolidado(ruta = '/panel/consolidado') {
  const router = createMemoryRouter(
    [
      { path: '/panel/consolidado', element: <ConsolidadoPage /> },
      { path: '/panel', element: <p>Pantalla del panel</p> },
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

const hoja = (zona: string) => screen.getByRole('region', { name: zona })
const tabla = (zona: string) =>
  screen.getByRole('table', { name: `Productos a armar para ${zona}, por categoría` })

beforeEach(() => {
  vi.clearAllMocks()
  api.obtenerConsolidado.mockResolvedValue(CONSOLIDADO)
  vi.mocked(zonasApi.listarZonas).mockResolvedValue([
    { id: 1, nombre: 'Zona Norte', activo: true },
    { id: 2, nombre: 'Zona Sur', activo: true },
  ] as Zona[])
})

afterEach(() => {
  vi.restoreAllMocks()
})

describe('agruparPorCategoria', () => {
  it('agrupa las filas consecutivas de cada categoría y suma sus bultos', () => {
    expect(agruparPorCategoria(CONSOLIDADO.zonas[0]!.filas)).toEqual([
      {
        categoria: 'Almacén',
        bultos: 10,
        filas: [CONSOLIDADO.zonas[0]!.filas[0], CONSOLIDADO.zonas[0]!.filas[1]],
      },
      { categoria: 'Bebidas', bultos: 5, filas: [CONSOLIDADO.zonas[0]!.filas[2]] },
    ])
    expect(agruparPorCategoria([])).toEqual([])
  })
})

describe('Consolidado de armado', () => {
  it('sin fecha muestra el próximo reparto, todas las zonas y los totales', async () => {
    renderConsolidado()

    expect(await screen.findByText('Reparto del martes 8/12')).toBeVisible()
    expect(api.obtenerConsolidado).toHaveBeenCalledWith({})
    expect(screen.getByText(/^Todas las zonas/)).toHaveTextContent(
      'Todas las zonas · 5 pedidos · 21 bultos',
    )
    expect(screen.getByLabelText('Fecha de entrega')).toHaveValue('2026-12-08')
  })

  it('arma una hoja por zona con sus pedidos y bultos', async () => {
    renderConsolidado()
    await screen.findByText('Reparto del martes 8/12')

    const titulos = screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)
    expect(titulos).toEqual(['Zona Norte', 'Zona Sur'])
    const norte = screen.getByRole('heading', { name: 'Zona Norte' }).closest('section')!
    expect(norte).toHaveTextContent('Reparto del martes 8/12 · 3 pedidos · 15 bultos')
    expect(norte).toHaveClass('hoja-consolidado')
    expect(
      within(hoja('Productos de Zona Sur')).getAllByRole('row', { name: 'Yerba 1kg' }),
    ).toHaveLength(1)
  })

  it('agrupa por categoría con código, producto, presentación, bultos y la casilla de armado', async () => {
    renderConsolidado()
    await screen.findByText('Reparto del martes 8/12')

    const norte = tabla('Zona Norte')
    expect(
      within(norte.querySelector('thead')!)
        .getAllByRole('columnheader')
        .map((c) => c.textContent),
    ).toEqual(['Código', 'Producto', 'Presentación', 'Bultos', 'Armado'])
    const categorias = [...norte.querySelectorAll('tbody th[scope=colgroup]')].map(
      (c) => c.textContent,
    )
    expect(categorias).toEqual(['Almacén · 10 bultos', 'Bebidas · 5 bultos'])
    // Cada categoría es su propio grupo de filas, en orden.
    const grupos = norte.querySelectorAll('tbody')
    expect(grupos).toHaveLength(2)
    expect(
      within(grupos[0] as HTMLElement)
        .getAllByRole('row')
        .slice(1)
        .map((r) => r.getAttribute('aria-label')),
    ).toEqual(['Aceite 900ml', 'Yerba 1kg'])
    const yerba = within(norte).getByRole('row', { name: 'Yerba 1kg' })
    expect(
      within(yerba)
        .getAllByRole('cell')
        .map((c) => c.textContent),
    ).toEqual(['P-11', 'Yerba 1kgBulto x10', 'Bulto x10', '6', ''])
  })

  it('lee fecha y zona de la URL; con zona muestra su nombre', async () => {
    api.obtenerConsolidado.mockResolvedValue({
      ...CONSOLIDADO,
      fecha: '2026-12-11',
      zona: 2,
      cantidad_pedidos: 2,
      total_bultos: 6,
      zonas: [CONSOLIDADO.zonas[1]!],
    })
    renderConsolidado('/panel/consolidado?fecha=2026-12-11&zona=2')

    expect(await screen.findByText('Reparto del viernes 11/12')).toBeVisible()
    expect(api.obtenerConsolidado).toHaveBeenCalledWith({ fecha: '2026-12-11', zona: 2 })
    expect(await screen.findByText(/^Zona Sur ·/)).toHaveTextContent(
      'Zona Sur · 2 pedidos · 6 bultos',
    )
  })

  it('cambiar la zona la guarda en la URL', async () => {
    const { user, url } = renderConsolidado('/panel/consolidado?fecha=2026-12-08')
    await screen.findByRole('option', { name: 'Zona Sur' })

    await user.selectOptions(screen.getByLabelText('Zona'), 'Zona Sur')

    expect(url().get('zona')).toBe('2')
    expect(url().get('fecha')).toBe('2026-12-08')
    await waitFor(() =>
      expect(api.obtenerConsolidado).toHaveBeenLastCalledWith({ fecha: '2026-12-08', zona: 2 }),
    )
  })

  it('el enlace de vuelta al panel conserva fecha y zona', async () => {
    renderConsolidado('/panel/consolidado?fecha=2026-12-11&zona=2')

    expect(await screen.findByRole('link', { name: 'Volver al panel' })).toHaveAttribute(
      'href',
      '/panel?fecha=2026-12-11&zona=2',
    )
  })

  it('sin filtros, el enlace vuelve al panel tal cual (próximo reparto)', async () => {
    const { user, router } = renderConsolidado()
    await screen.findByText('Reparto del martes 8/12')

    await user.click(screen.getByRole('link', { name: 'Volver al panel' }))

    expect(router.state.location.pathname).toBe('/panel')
    expect(router.state.location.search).toBe('')
  })

  it('sin pedidos para armar muestra el estado vacío y no ofrece imprimir', async () => {
    api.obtenerConsolidado.mockResolvedValue({
      ...CONSOLIDADO,
      cantidad_pedidos: 0,
      total_bultos: 0,
      zonas: [],
    })
    renderConsolidado()

    expect(await screen.findByText('No hay pedidos para armar en esta fecha.')).toBeVisible()
    expect(screen.queryByRole('table')).toBeNull()
    expect(screen.queryByRole('button', { name: 'Imprimir' })).toBeNull()
  })

  it('con una zona sin pedidos (hoja vacía) también muestra el estado vacío', async () => {
    api.obtenerConsolidado.mockResolvedValue({
      ...CONSOLIDADO,
      zona: 1,
      cantidad_pedidos: 0,
      total_bultos: 0,
      zonas: [
        { zona: { id: 1, nombre: 'Zona Norte' }, cantidad_pedidos: 0, total_bultos: 0, filas: [] },
      ],
    })
    renderConsolidado('/panel/consolidado?zona=1')

    expect(await screen.findByText('No hay pedidos para armar en esta fecha.')).toBeVisible()
    expect(
      screen.getByText(/Entran los pedidos confirmados y en preparación de Zona Norte/),
    ).toBeVisible()
  })

  it('«Imprimir» abre la impresión del navegador', async () => {
    const imprimir = vi.spyOn(window, 'print').mockImplementation(() => {})
    const { user } = renderConsolidado()
    await screen.findByText('Reparto del martes 8/12')

    await user.click(screen.getByRole('button', { name: 'Imprimir' }))

    expect(imprimir).toHaveBeenCalledOnce()
  })

  it('si falla muestra el error y permite reintentar', async () => {
    const { errorHttp } = await import('../../pedidos/__tests__/datos')
    api.obtenerConsolidado.mockRejectedValueOnce(errorHttp(403))
    const { user } = renderConsolidado()

    const alerta = await screen.findByRole('alert')
    expect(alerta).toHaveTextContent('No tenés permiso para realizar esta acción.')
    await user.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await screen.findByText('Reparto del martes 8/12')).toBeVisible()
  })
})
