import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as clientesApi from '../../../api/clientes'
import * as listasApi from '../../../api/listasPrecios'
import * as zonasApi from '../../../api/zonas'
import { MENSAJES_CUIT } from '../../../lib/cuit'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Paginado } from '../../../types/api'
import type { ListaPrecios } from '../../../types/catalogo'
import type { Cliente } from '../../../types/cliente'
import type { Rol } from '../../../types/usuario'
import type { Zona } from '../../../types/zona'
import { AuthContext, type AuthContextValue } from '../../auth/AuthContext'
import { ClientesPage } from '../ClientesPage'

vi.mock('../../../api/clientes', () => ({
  listarClientes: vi.fn(),
  crearCliente: vi.fn(),
  editarCliente: vi.fn(),
  activarCliente: vi.fn(),
  desactivarCliente: vi.fn(),
}))
vi.mock('../../../api/zonas', () => ({ listarZonas: vi.fn() }))
vi.mock('../../../api/listasPrecios', () => ({ listarListas: vi.fn() }))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(clientesApi)
const zonasMock = vi.mocked(zonasApi)
const listasMock = vi.mocked(listasApi)

function listaPrecios(id: number, nombre: string, activo = true): ListaPrecios {
  return {
    id,
    nombre,
    activo,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
  }
}

const MINORISTA = listaPrecios(1, 'Minorista')
const MAYORISTA = listaPrecios(2, 'Mayorista')
const VIEJA_LISTA = listaPrecios(3, 'Lista Vieja', false)

function zona(id: number, nombre: string, activo = true): Zona {
  return {
    id,
    nombre,
    dias_reparto: [1, 4],
    hora_corte: '18:00:00',
    monto_minimo: '150000.00',
    activo,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
  }
}

const NORTE = zona(1, 'Zona Norte')
const SUR = zona(2, 'Zona Sur')
const VIEJA = zona(3, 'Zona Vieja', false)

function cliente(id: number, datos: Partial<Cliente> = {}): Cliente {
  return {
    id,
    razon_social: `Razón ${id} S.R.L.`,
    nombre_fantasia: `Comercio ${id}`,
    cuit: '20-12345678-6',
    direccion: 'San Martín 450',
    localidad: 'Villa María',
    telefono: '0353 452-1234',
    zona: { id: NORTE.id, nombre: NORTE.nombre },
    lista_precios: { id: MINORISTA.id, nombre: MINORISTA.nombre },
    activo: true,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
    ...datos,
  }
}

const ROSA = cliente(1, {
  nombre_fantasia: 'Almacén Doña Rosa',
  razon_social: 'Rosa Gómez S.R.L.',
  cuit: '30-71234567-1',
})
const PEPE = cliente(2, {
  nombre_fantasia: 'Kiosco Pepe',
  razon_social: 'José Pérez',
  localidad: 'Villa Nueva',
  zona: { id: VIEJA.id, nombre: VIEJA.nombre },
  activo: false,
})

function pagina(results: Cliente[], extra: Partial<Paginado<Cliente>> = {}) {
  return { count: results.length, next: null, previous: null, results, ...extra }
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

function renderPagina(rol: Rol = 'ADMIN') {
  const auth: AuthContextValue = {
    usuario: { id: 1, email: 'ana@example.com', nombre: 'Ana', rol, comercio: null },
    cargando: false,
    motivoSinSesion: 'sin-sesion',
    login: vi.fn(),
    logout: vi.fn(),
    actualizarUsuario: vi.fn(),
  }
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <AuthContext value={auth}>
        <ClientesPage />
      </AuthContext>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

async function tabla() {
  return screen.findByRole('table', { name: 'Clientes' })
}

function filaDe(t: HTMLElement, nombre: string) {
  return within(t).getByText(nombre).closest('tr')!
}

function ultimaLlamada() {
  return api.listarClientes.mock.calls.at(-1)![0]
}

beforeEach(() => {
  vi.clearAllMocks()
  api.listarClientes.mockResolvedValue(pagina([ROSA, PEPE]))
  listasMock.listarListas.mockImplementation(async ({ activo } = {}) =>
    [MAYORISTA, MINORISTA, VIEJA_LISTA].filter((l) => activo === undefined || l.activo === activo),
  )
  zonasMock.listarZonas.mockImplementation(async ({ activo } = {}) =>
    [NORTE, SUR, VIEJA].filter((z) => activo === undefined || z.activo === activo),
  )
})

describe('listado', () => {
  it('muestra comercio, CUIT, localidad, zona, lista y estado', async () => {
    renderPagina()
    const t = await tabla()

    expect(
      within(t)
        .getAllByRole('columnheader')
        .map((th) => th.textContent),
    ).toEqual(['Comercio', 'CUIT', 'Localidad', 'Zona', 'Lista', 'Estado', 'Acciones'])
    const rosa = within(filaDe(t, 'Almacén Doña Rosa'))
      .getAllByRole('cell')
      .map((c) => c.textContent)
    expect(rosa.slice(0, 6)).toEqual([
      'Almacén Doña RosaRosa Gómez S.R.L.',
      '30-71234567-1',
      'Villa María',
      'Zona Norte',
      'Minorista',
      'Activo',
    ])
    expect(within(filaDe(t, 'Kiosco Pepe')).getByText('Inactivo')).toBeInTheDocument()
  })

  it('en celular muestra los mismos clientes como tarjetas', async () => {
    renderPagina()
    const lista = await screen.findByRole('list', { name: 'Clientes' })

    const tarjetas = within(lista).getAllByRole('listitem')
    expect(tarjetas).toHaveLength(2)
    expect(tarjetas[1]).toHaveTextContent('Kiosco Pepe')
    expect(tarjetas[1]).toHaveTextContent('LocalidadVilla Nueva')
    expect(within(tarjetas[1]).getByRole('button', { name: 'Activar Kiosco Pepe' })).toBeVisible()
  })

  it('busca por nombre o CUIT con debounce (una sola consulta)', async () => {
    const user = renderPagina()
    await tabla()
    api.listarClientes.mockClear()

    await user.type(screen.getByLabelText('Buscar'), '30712345671')

    await waitFor(() => expect(api.listarClientes).toHaveBeenCalledTimes(1))
    expect(ultimaLlamada()).toEqual({
      search: '30712345671',
      zona: undefined,
      activo: undefined,
      page: 1,
    })
  })

  it('filtra por zona (incluye las inactivas) y por estado', async () => {
    const user = renderPagina()
    await tabla()

    const selectZona = screen.getByLabelText('Zona')
    await within(selectZona).findByRole('option', { name: 'Zona Vieja (inactiva)' })
    await user.selectOptions(selectZona, '2')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ zona: 2 }))
    await user.selectOptions(screen.getByLabelText('Estado'), 'inactivos')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ zona: 2, activo: false }))
  })

  it('pagina y un filtro nuevo vuelve a la primera pagina', async () => {
    api.listarClientes.mockResolvedValue(
      pagina([ROSA, PEPE], { count: 45, next: 'http://x/?page=2' }),
    )
    const user = renderPagina()
    await tabla()

    expect(screen.getByText('1–20 de 45 · Página 1 de 3')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Siguiente' }))
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ page: 2 }))

    await user.selectOptions(screen.getByLabelText('Estado'), 'activos')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ page: 1, activo: true }))
  })

  it('sin resultados con filtros lo dice', async () => {
    api.listarClientes.mockResolvedValue(pagina([]))
    const user = renderPagina()
    expect(await screen.findByText('Todavía no hay clientes cargados.')).toBeInTheDocument()

    await user.type(screen.getByLabelText('Buscar'), 'nadie')

    expect(
      await screen.findByText('No hay clientes que coincidan con la búsqueda.'),
    ).toBeInTheDocument()
  })
})

describe('operador', () => {
  it('ve el listado y el detalle, sin botones de escritura', async () => {
    const user = renderPagina('OPERADOR')
    const t = await tabla()

    expect(screen.queryByRole('button', { name: 'Nuevo cliente' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Editar/ })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^(Desactivar|Activar)/ })).not.toBeInTheDocument()

    await user.click(
      within(filaDe(t, 'Almacén Doña Rosa')).getByRole('button', { name: 'Ver Almacén Doña Rosa' }),
    )
    const detalle = screen.getByRole('dialog', { name: 'Almacén Doña Rosa' })
    for (const texto of [
      'Rosa Gómez S.R.L.',
      '30-71234567-1',
      'San Martín 450',
      'Villa María',
      '0353 452-1234',
      'Zona Norte',
    ]) {
      expect(within(detalle).getByText(texto)).toBeInTheDocument()
    }
    await user.click(within(detalle).getByRole('button', { name: 'Cerrar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})

describe('crear cliente', () => {
  async function abrirAlta(user: ReturnType<typeof userEvent.setup>) {
    await tabla()
    await user.click(screen.getByRole('button', { name: 'Nuevo cliente' }))
    return screen.getByRole('dialog', { name: 'Nuevo cliente' })
  }

  async function completar(
    user: ReturnType<typeof userEvent.setup>,
    dialogo: HTMLElement,
    cuit = '30712345671',
  ) {
    await user.type(within(dialogo).getByLabelText('Nombre de fantasía'), 'Almacén Doña Rosa')
    await user.type(within(dialogo).getByLabelText('Razón social'), 'Rosa Gómez S.R.L.')
    await user.type(within(dialogo).getByLabelText('CUIT'), cuit)
    await user.type(within(dialogo).getByLabelText('Dirección'), 'San Martín 450')
    await user.type(within(dialogo).getByLabelText('Localidad'), 'Villa María')
    await user.type(within(dialogo).getByLabelText('Teléfono'), '0353 452-1234')
    await within(dialogo).findByRole('option', { name: 'Zona Norte' })
    await user.selectOptions(within(dialogo).getByLabelText('Zona'), '1')
    await within(dialogo).findByRole('option', { name: 'Minorista' })
    await user.selectOptions(within(dialogo).getByLabelText('Lista de precios'), '1')
  }

  it('el selector de zona solo ofrece zonas activas', async () => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await within(dialogo).findByRole('option', { name: 'Zona Norte' })
    const opciones = within(within(dialogo).getByLabelText('Zona'))
      .getAllByRole('option')
      .map((o) => o.textContent)
    expect(opciones).toEqual(['Elegí una zona', 'Zona Norte', 'Zona Sur'])
    expect(zonasMock.listarZonas).toHaveBeenCalledWith({ activo: true })
  })

  it('valida con Zod todos los campos', async () => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await user.click(within(dialogo).getByRole('button', { name: 'Crear cliente' }))

    expect(await within(dialogo).findByLabelText('Nombre de fantasía')).toHaveAccessibleDescription(
      'Ingresá el nombre de fantasía',
    )
    expect(within(dialogo).getByLabelText('Razón social')).toHaveAccessibleDescription(
      'Ingresá la razón social',
    )
    expect(within(dialogo).getByLabelText('CUIT')).toHaveAccessibleDescription(
      expect.stringContaining('Ingresá el CUIT'),
    )
    expect(within(dialogo).getByLabelText('Zona')).toHaveAccessibleDescription('Elegí una zona')
    expect(api.crearCliente).not.toHaveBeenCalled()
  })

  it.each([
    ['30-7123456', MENSAJES_CUIT.formato],
    ['30-71234567-2', MENSAJES_CUIT.verificador],
  ])('valida el CUIT %s', async (cuit, mensaje) => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await completar(user, dialogo, cuit)
    await user.click(within(dialogo).getByRole('button', { name: 'Crear cliente' }))

    expect(await within(dialogo).findByLabelText('CUIT')).toHaveAccessibleDescription(
      expect.stringContaining(mensaje),
    )
    expect(api.crearCliente).not.toHaveBeenCalled()
  })

  it('muestra los errores del backend (400) debajo de cada campo, incluida la zona inactiva', async () => {
    api.crearCliente.mockRejectedValue(
      errorHttp(400, {
        cuit: ['Ya existe un cliente con este CUIT.'],
        zona: ['La zona Zona Norte está inactiva: elegí una zona activa.'],
      }),
    )
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await completar(user, dialogo)
    await user.click(within(dialogo).getByRole('button', { name: 'Crear cliente' }))

    expect(await within(dialogo).findByLabelText('CUIT')).toHaveAccessibleDescription(
      expect.stringContaining('Ya existe un cliente con este CUIT.'),
    )
    expect(within(dialogo).getByLabelText('Zona')).toHaveAccessibleDescription(
      'La zona Zona Norte está inactiva: elegí una zona activa.',
    )
    expect(within(dialogo).queryByRole('alert')).not.toBeInTheDocument()
  })

  it('la regla RN-09 sin campo se muestra como mensaje general', async () => {
    api.crearCliente.mockRejectedValue(
      errorHttp(400, {
        codigo: 'RN-09',
        detalle: 'La zona Zona Norte está inactiva: elegí una zona activa.',
      }),
    )
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await completar(user, dialogo)
    await user.click(within(dialogo).getByRole('button', { name: 'Crear cliente' }))

    expect(await within(dialogo).findByRole('alert')).toHaveTextContent(
      'La zona Zona Norte está inactiva: elegí una zona activa.',
    )
  })

  it('crea el cliente con el CUIT normalizado y la zona como numero', async () => {
    api.crearCliente.mockResolvedValue(ROSA)
    const user = renderPagina()
    const dialogo = await abrirAlta(user)
    const consultasAntes = api.listarClientes.mock.calls.length

    await completar(user, dialogo)
    await user.click(within(dialogo).getByRole('button', { name: 'Crear cliente' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.crearCliente).toHaveBeenCalledWith({
      razon_social: 'Rosa Gómez S.R.L.',
      nombre_fantasia: 'Almacén Doña Rosa',
      cuit: '30-71234567-1',
      direccion: 'San Martín 450',
      localidad: 'Villa María',
      telefono: '0353 452-1234',
      zona: 1,
      lista_precios: 1,
    })
    expect(toast.success).toHaveBeenCalledWith(
      'Cliente Almacén Doña Rosa creado.',
      expect.anything(),
    )
    expect(api.listarClientes.mock.calls.length).toBeGreaterThan(consultasAntes)
  })
})

describe('editar cliente', () => {
  it('carga los datos actuales y guarda los cambios', async () => {
    api.editarCliente.mockResolvedValue({ ...ROSA, telefono: '351 555-0000' })
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Almacén Doña Rosa')).getByRole('button', {
        name: 'Editar Almacén Doña Rosa',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar cliente' })

    expect(within(dialogo).getByLabelText('CUIT')).toHaveValue('30-71234567-1')
    await within(dialogo).findByRole('option', { name: 'Zona Sur' })
    expect(within(dialogo).getByLabelText('Zona')).toHaveValue('1')
    await user.clear(within(dialogo).getByLabelText('Teléfono'))
    await user.type(within(dialogo).getByLabelText('Teléfono'), '351 555-0000')
    await user.selectOptions(within(dialogo).getByLabelText('Zona'), '2')
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.editarCliente).toHaveBeenCalledWith(
      1,
      expect.objectContaining({
        telefono: '351 555-0000',
        zona: 2,
        cuit: '30-71234567-1',
      }),
    )
  })

  it('un cliente de una zona inactiva la conserva como opcion marcada', async () => {
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Kiosco Pepe')).getByRole('button', {
        name: 'Editar Kiosco Pepe',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar cliente' })

    await within(dialogo).findByRole('option', { name: 'Zona Norte' })
    expect(within(dialogo).getByLabelText('Zona')).toHaveDisplayValue('Zona Vieja (inactiva)')
  })
})

describe('activar y desactivar', () => {
  it('desactiva despues de confirmar, con toast y refresco', async () => {
    api.desactivarCliente.mockResolvedValue({ ...ROSA, activo: false })
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Almacén Doña Rosa')).getByRole('button', {
        name: 'Desactivar Almacén Doña Rosa',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Desactivar cliente' })
    expect(dialogo).toHaveTextContent('no va a poder hacer pedidos')

    await user.click(within(dialogo).getByRole('button', { name: 'Desactivar' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.desactivarCliente).toHaveBeenCalledWith(1)
    expect(toast.success).toHaveBeenCalledWith(
      'Cliente Almacén Doña Rosa desactivado.',
      expect.anything(),
    )
  })

  it('RN-09: activar con la zona inactiva muestra el motivo y no cierra el dialogo', async () => {
    const detalle =
      'No se puede activar Kiosco Pepe: su zona Zona Vieja está inactiva. Activá la zona o pasá el cliente a otra zona primero.'
    api.activarCliente.mockRejectedValue(errorHttp(409, { codigo: 'RN-09', detalle }))
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Kiosco Pepe')).getByRole('button', {
        name: 'Activar Kiosco Pepe',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Activar cliente' })
    expect(dialogo).toHaveTextContent('Su zona (Zona Vieja) tiene que estar activa.')

    await user.click(within(dialogo).getByRole('button', { name: 'Activar' }))

    expect(await within(dialogo).findByRole('alert')).toHaveTextContent(detalle)
    expect(within(dialogo).getByRole('button', { name: 'Cerrar' })).toBeInTheDocument()
    expect(toast.error).not.toHaveBeenCalled()
  })
})

describe('lista de precios del cliente (HU-07)', () => {
  async function abrirAltaLista(user: ReturnType<typeof userEvent.setup>) {
    await tabla()
    await user.click(screen.getByRole('button', { name: 'Nuevo cliente' }))
    return screen.getByRole('dialog', { name: 'Nuevo cliente' })
  }

  it('el selector de lista solo ofrece listas activas y es obligatorio', async () => {
    const user = renderPagina()
    const dialogo = await abrirAltaLista(user)

    const select = within(dialogo).getByLabelText('Lista de precios')
    await within(select).findByRole('option', { name: 'Minorista' })
    expect(
      within(select)
        .getAllByRole('option')
        .map((o) => o.textContent),
    ).toEqual(['Elegí una lista', 'Mayorista', 'Minorista'])
    expect(listasMock.listarListas).toHaveBeenCalledWith({ activo: true })

    await user.click(within(dialogo).getByRole('button', { name: 'Crear cliente' }))
    expect(await within(dialogo).findByText('Elegí una lista de precios')).toBeInTheDocument()
    expect(api.crearCliente).not.toHaveBeenCalled()
  })

  it('al editar conserva la lista actual aunque esté inactiva y permite cambiarla', async () => {
    api.listarClientes.mockResolvedValue(
      pagina([{ ...ROSA, lista_precios: { id: VIEJA_LISTA.id, nombre: VIEJA_LISTA.nombre } }]),
    )
    api.editarCliente.mockResolvedValue(ROSA)
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'Almacén Doña Rosa')).getByRole('button', {
        name: 'Editar Almacén Doña Rosa',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar cliente' })
    const select = within(dialogo).getByLabelText('Lista de precios')

    await within(select).findByRole('option', { name: 'Mayorista' })
    expect(select).toHaveValue('3')
    expect(
      within(select).getByRole('option', { name: 'Lista Vieja (inactiva)' }),
    ).toBeInTheDocument()

    await user.selectOptions(select, '2')
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() =>
      expect(api.editarCliente).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ lista_precios: 2 }),
      ),
    )
  })

  it('muestra debajo del campo el 400 de lista inactiva', async () => {
    api.crearCliente.mockRejectedValue(
      errorHttp(400, {
        lista_precios: ['La lista de precios Minorista está inactiva: elegí una lista activa.'],
      }),
    )
    const user = renderPagina()
    const dialogo = await abrirAltaLista(user)

    await user.type(within(dialogo).getByLabelText('Nombre de fantasía'), 'Almacén')
    await user.type(within(dialogo).getByLabelText('Razón social'), 'Almacén S.A.')
    await user.type(within(dialogo).getByLabelText('CUIT'), '30712345671')
    await user.type(within(dialogo).getByLabelText('Dirección'), 'San Martín 1')
    await user.type(within(dialogo).getByLabelText('Localidad'), 'Villa María')
    await user.type(within(dialogo).getByLabelText('Teléfono'), '1')
    await within(dialogo).findByRole('option', { name: 'Zona Norte' })
    await user.selectOptions(within(dialogo).getByLabelText('Zona'), '1')
    await within(dialogo).findByRole('option', { name: 'Minorista' })
    await user.selectOptions(within(dialogo).getByLabelText('Lista de precios'), '1')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear cliente' }))

    await waitFor(() =>
      expect(within(dialogo).getByLabelText('Lista de precios')).toHaveAccessibleDescription(
        'La lista de precios Minorista está inactiva: elegí una lista activa.',
      ),
    )
  })

  it('ADMIN filtra por lista (incluye las inactivas)', async () => {
    const user = renderPagina()
    await tabla()

    const select = screen.getByLabelText('Lista')
    await within(select).findByRole('option', { name: 'Lista Vieja (inactiva)' })
    await user.selectOptions(select, '2')

    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ lista_precios: 2, page: 1 }))
  })

  it('OPERADOR ve la columna Lista pero no el filtro (no puede leer las listas)', async () => {
    renderPagina('OPERADOR')
    const t = await tabla()

    expect(within(filaDe(t, 'Almacén Doña Rosa')).getByText('Minorista')).toBeInTheDocument()
    expect(screen.queryByLabelText('Lista')).not.toBeInTheDocument()
    expect(listasMock.listarListas).not.toHaveBeenCalled()
  })

  it('el detalle muestra la lista de precios', async () => {
    const user = renderPagina('OPERADOR')
    await user.click(
      within(filaDe(await tabla(), 'Almacén Doña Rosa')).getByRole('button', {
        name: 'Ver Almacén Doña Rosa',
      }),
    )

    expect(screen.getByRole('dialog')).toHaveTextContent('Lista de preciosMinorista')
  })
})
