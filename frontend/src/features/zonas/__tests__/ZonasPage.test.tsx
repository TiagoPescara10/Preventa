import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as zonasApi from '../../../api/zonas'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Zona } from '../../../types/zona'
import { MENSAJE_RN09 } from '../mensajes'
import { ZonasPage } from '../ZonasPage'

vi.mock('../../../api/zonas', () => ({
  listarZonas: vi.fn(),
  crearZona: vi.fn(),
  editarZona: vi.fn(),
  activarZona: vi.fn(),
  desactivarZona: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(zonasApi)

function zona(id: number, datos: Partial<Zona> = {}): Zona {
  return {
    id,
    nombre: `Zona ${id}`,
    dias_reparto: [1, 4],
    hora_corte: '18:00:00',
    monto_minimo: '150000.00',
    activo: true,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
    ...datos,
  }
}

const NORTE = zona(1, { nombre: 'Zona Norte' })
const CENTRO = zona(2, {
  nombre: 'Zona Centro',
  dias_reparto: [0, 2, 5],
  hora_corte: '17:30:00',
  monto_minimo: '98500.50',
  activo: false,
})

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

function renderPagina() {
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <ZonasPage />
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

/** Tabla de escritorio (en celular se muestran tarjetas con los mismos datos). */
async function tabla() {
  return screen.findByRole('table', { name: 'Zonas de reparto' })
}

function filaDe(tablaZonas: HTMLElement, nombre: string) {
  return within(tablaZonas).getByRole('cell', { name: nombre }).closest('tr')!
}

/** Quita los espacios duros que usa Intl en "$ 150.000,00". */
function texto(el: HTMLElement) {
  return el.textContent!.replace(/\s/g, ' ')
}

beforeEach(() => {
  vi.clearAllMocks()
  api.listarZonas.mockResolvedValue([CENTRO, NORTE])
})

describe('listado', () => {
  it('muestra dias abreviados, hora de corte, monto en pesos y estado', async () => {
    renderPagina()
    const t = await tabla()

    const norte = filaDe(t, 'Zona Norte')
    const celdas = within(norte).getAllByRole('cell').map(texto)
    expect(celdas.slice(0, 5)).toEqual([
      'Zona Norte',
      'Mar, VieMartes, Viernes',
      '18:00',
      '$ 150.000,00',
      'Activa',
    ])
    const centro = within(filaDe(t, 'Zona Centro')).getAllByRole('cell').map(texto)
    expect(centro.slice(1, 5)).toEqual([
      'Lun, Mié, SábLunes, Miércoles, Sábado',
      '17:30',
      '$ 98.500,50',
      'Inactiva',
    ])
  })

  it('los dias abreviados se leen completos en lectores de pantalla', async () => {
    renderPagina()
    const norte = filaDe(await tabla(), 'Zona Norte')

    expect(within(norte).getByText('Mar, Vie')).toHaveAttribute('aria-hidden', 'true')
    expect(within(norte).getByText('Martes, Viernes')).toHaveClass('sr-only')
  })

  it('en celular muestra las mismas zonas como tarjetas', async () => {
    renderPagina()
    const lista = await screen.findByRole('list', { name: 'Zonas de reparto' })

    const tarjetas = within(lista).getAllByRole('listitem')
    expect(tarjetas).toHaveLength(2)
    expect(texto(tarjetas[1])).toContain('Mínimo$ 150.000,00')
    expect(within(tarjetas[1]).getByRole('button', { name: 'Editar Zona Norte' })).toBeVisible()
  })

  it('filtra por estado', async () => {
    const user = renderPagina()
    await tabla()

    await user.selectOptions(screen.getByLabelText('Estado'), 'inactivas')
    await waitFor(() => expect(api.listarZonas).toHaveBeenLastCalledWith({ activo: false }))
    await user.selectOptions(screen.getByLabelText('Estado'), 'activas')
    await waitFor(() => expect(api.listarZonas).toHaveBeenLastCalledWith({ activo: true }))
    await user.selectOptions(screen.getByLabelText('Estado'), '')
    await waitFor(() => expect(api.listarZonas).toHaveBeenLastCalledWith({ activo: undefined }))
  })

  it('sin zonas invita a crear la primera', async () => {
    api.listarZonas.mockResolvedValue([])
    renderPagina()

    expect(await screen.findByText('Todavía no hay zonas. Creá la primera.')).toBeInTheDocument()
  })

  it('si falla la carga muestra el error y permite reintentar', async () => {
    // La query reintenta antes de mostrar el error.
    api.listarZonas.mockRejectedValue(new AxiosError('Network Error', 'ERR_NETWORK', config))
    const user = renderPagina()

    const alerta = await screen.findByRole('alert', {}, { timeout: 5000 })
    expect(alerta).toHaveTextContent('No se pudo conectar con el servidor')
    expect(toast.error).not.toHaveBeenCalled()

    api.listarZonas.mockResolvedValue([CENTRO, NORTE])
    await user.click(within(alerta).getByRole('button', { name: 'Reintentar' }))

    expect(await tabla()).toBeInTheDocument()
  })
})

describe('crear zona', () => {
  async function abrirAlta(user: ReturnType<typeof userEvent.setup>) {
    await tabla()
    await user.click(screen.getByRole('button', { name: 'Nueva zona' }))
    return screen.getByRole('dialog', { name: 'Nueva zona' })
  }

  it('valida con Zod: nombre, al menos un dia, hora y monto', async () => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await user.click(within(dialogo).getByRole('button', { name: 'Crear zona' }))

    expect(await within(dialogo).findByLabelText('Nombre')).toHaveAccessibleDescription(
      'Ingresá el nombre de la zona',
    )
    expect(
      within(dialogo).getByRole('group', { name: 'Días de reparto' }),
    ).toHaveAccessibleDescription('Elegí al menos un día de reparto')
    expect(within(dialogo).getByLabelText('Hora de corte')).toHaveAccessibleDescription(
      expect.stringContaining('Ingresá la hora de corte'),
    )
    expect(within(dialogo).getByLabelText('Monto mínimo ($)')).toHaveAccessibleDescription(
      'Ingresá el monto mínimo',
    )
    expect(api.crearZona).not.toHaveBeenCalled()
  })

  it.each([
    ['-100', 'El monto mínimo no puede ser negativo'],
    ['12,345', 'Ingresá un monto válido, con hasta 2 decimales'],
    ['abc', 'Ingresá un monto válido, con hasta 2 decimales'],
  ])('rechaza el monto %s', async (monto, mensaje) => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await user.type(within(dialogo).getByLabelText('Monto mínimo ($)'), monto)
    await user.click(within(dialogo).getByRole('button', { name: 'Crear zona' }))

    expect(await within(dialogo).findByLabelText('Monto mínimo ($)')).toHaveAccessibleDescription(
      mensaje,
    )
  })

  it('muestra los errores del backend (400) debajo de cada campo', async () => {
    api.crearZona.mockRejectedValue(
      errorHttp(400, {
        nombre: ['Ya existe una zona con este nombre.'],
        dias_reparto: ['Hay días de reparto repetidos.'],
      }),
    )
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await user.type(within(dialogo).getByLabelText('Nombre'), 'zona norte')
    await user.click(within(dialogo).getByLabelText('Martes'))
    await user.type(within(dialogo).getByLabelText('Hora de corte'), '18:00')
    await user.type(within(dialogo).getByLabelText('Monto mínimo ($)'), '1000')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear zona' }))

    expect(await within(dialogo).findByLabelText('Nombre')).toHaveAccessibleDescription(
      'Ya existe una zona con este nombre.',
    )
    expect(
      within(dialogo).getByRole('group', { name: 'Días de reparto' }),
    ).toHaveAccessibleDescription('Hay días de reparto repetidos.')
    expect(within(dialogo).queryByRole('alert')).not.toBeInTheDocument()
    expect(toast.success).not.toHaveBeenCalled()
  })

  it('crea la zona con dias ordenados y monto con punto, avisa y refresca', async () => {
    api.crearZona.mockResolvedValue(zona(9, { nombre: 'Zona Oeste' }))
    const user = renderPagina()
    const dialogo = await abrirAlta(user)
    const consultasAntes = api.listarZonas.mock.calls.length

    await user.type(within(dialogo).getByLabelText('Nombre'), '  Zona Oeste ')
    await user.click(within(dialogo).getByLabelText('Viernes'))
    await user.click(within(dialogo).getByLabelText('Lunes'))
    await user.type(within(dialogo).getByLabelText('Hora de corte'), '17:30')
    await user.type(within(dialogo).getByLabelText('Monto mínimo ($)'), '120000,50')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear zona' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.crearZona).toHaveBeenCalledWith({
      nombre: 'Zona Oeste',
      dias_reparto: [0, 4],
      hora_corte: '17:30',
      monto_minimo: '120000.50',
    })
    expect(toast.success).toHaveBeenCalledWith('Zona Zona Oeste creada.', expect.anything())
    expect(api.listarZonas.mock.calls.length).toBeGreaterThan(consultasAntes)
  })
})

describe('editar zona', () => {
  it('carga los valores actuales y guarda los cambios', async () => {
    api.editarZona.mockResolvedValue({ ...NORTE, hora_corte: '16:00:00' })
    const user = renderPagina()
    await tabla()

    await user.click(
      within(filaDe(await tabla(), 'Zona Norte')).getByRole('button', {
        name: 'Editar Zona Norte',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar zona' })

    expect(within(dialogo).getByLabelText('Nombre')).toHaveValue('Zona Norte')
    expect(within(dialogo).getByLabelText('Martes')).toBeChecked()
    expect(within(dialogo).getByLabelText('Viernes')).toBeChecked()
    expect(within(dialogo).getByLabelText('Lunes')).not.toBeChecked()
    expect(within(dialogo).getByLabelText('Hora de corte')).toHaveValue('18:00')
    expect(within(dialogo).getByLabelText('Monto mínimo ($)')).toHaveValue('150000.00')

    await user.click(within(dialogo).getByLabelText('Viernes'))
    await user.click(within(dialogo).getByLabelText('Sábado'))
    await user.clear(within(dialogo).getByLabelText('Hora de corte'))
    await user.type(within(dialogo).getByLabelText('Hora de corte'), '16:00')
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.editarZona).toHaveBeenCalledWith(1, {
      nombre: 'Zona Norte',
      dias_reparto: [1, 5],
      hora_corte: '16:00',
      monto_minimo: '150000.00',
    })
    expect(toast.success).toHaveBeenCalledWith(
      'Cambios de Zona Norte guardados.',
      expect.anything(),
    )
  })

  it('no permite dejar la zona sin dias de reparto', async () => {
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Zona Norte')).getByRole('button', {
        name: 'Editar Zona Norte',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar zona' })

    await user.click(within(dialogo).getByLabelText('Martes'))
    await user.click(within(dialogo).getByLabelText('Viernes'))
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    expect(await within(dialogo).findByText('Elegí al menos un día de reparto')).toBeInTheDocument()
    expect(api.editarZona).not.toHaveBeenCalled()
  })
})

describe('activar y desactivar', () => {
  it('desactiva despues de confirmar, con toast y refresco del listado', async () => {
    api.desactivarZona.mockResolvedValue({ ...NORTE, activo: false })
    const user = renderPagina()
    const consultasAntes = (await tabla()) && api.listarZonas.mock.calls.length

    await user.click(
      within(filaDe(await tabla(), 'Zona Norte')).getByRole('button', {
        name: 'Desactivar Zona Norte',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Desactivar zona' })
    expect(dialogo).toHaveTextContent('Solo se puede desactivar si no tiene clientes activos')
    await user.click(within(dialogo).getByRole('button', { name: 'Desactivar' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.desactivarZona).toHaveBeenCalledWith(1)
    expect(toast.success).toHaveBeenCalledWith('Zona Zona Norte desactivada.', expect.anything())
    expect(api.listarZonas.mock.calls.length).toBeGreaterThan(consultasAntes)
  })

  it('cancelar la confirmacion no desactiva', async () => {
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Zona Norte')).getByRole('button', {
        name: 'Desactivar Zona Norte',
      }),
    )

    await user.click(screen.getByRole('button', { name: 'Cancelar' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(api.desactivarZona).not.toHaveBeenCalled()
  })

  it('activa una zona inactiva despues de confirmar', async () => {
    api.activarZona.mockResolvedValue({ ...CENTRO, activo: true })
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Zona Centro')).getByRole('button', {
        name: 'Activar Zona Centro',
      }),
    )

    await user.click(
      within(screen.getByRole('dialog', { name: 'Activar zona' })).getByRole('button', {
        name: 'Activar',
      }),
    )

    await waitFor(() => expect(api.activarZona).toHaveBeenCalledWith(2))
    expect(toast.success).toHaveBeenCalledWith('Zona Zona Centro activada.', expect.anything())
  })

  it('RN-09: con clientes activos muestra un mensaje claro y no cierra el dialogo', async () => {
    api.desactivarZona.mockRejectedValue(
      errorHttp(409, {
        codigo: 'RN-09',
        detalle: 'No se puede desactivar la zona Zona Norte: tiene 3 cliente(s) activo(s).',
      }),
    )
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Zona Norte')).getByRole('button', {
        name: 'Desactivar Zona Norte',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Desactivar zona' })

    await user.click(within(dialogo).getByRole('button', { name: 'Desactivar' }))

    expect(await within(dialogo).findByRole('alert')).toHaveTextContent(MENSAJE_RN09)
    expect(MENSAJE_RN09).toMatch(/^La zona tiene clientes activos/)
    expect(within(dialogo).getByRole('button', { name: 'Cerrar' })).toBeInTheDocument()
    expect(toast.success).not.toHaveBeenCalled()
    expect(toast.error).not.toHaveBeenCalled()
  })
})
