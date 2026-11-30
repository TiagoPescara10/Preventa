import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as clientesApi from '../../../api/clientes'
import * as usuariosApi from '../../../api/usuarios'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Paginado } from '../../../types/api'
import type { Cliente } from '../../../types/cliente'
import type { UsuarioAdmin } from '../../../types/usuario'
import { AuthContext, type AuthContextValue } from '../../auth/AuthContext'
import { UsuariosPage } from '../UsuariosPage'

vi.mock('../../../api/usuarios', () => ({
  listarUsuarios: vi.fn(),
  crearUsuario: vi.fn(),
  editarUsuario: vi.fn(),
  activarUsuario: vi.fn(),
  desactivarUsuario: vi.fn(),
}))
vi.mock('../../../api/clientes', () => ({ listarClientes: vi.fn() }))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(usuariosApi)
const clientes = vi.mocked(clientesApi)

function usuario(id: number, datos: Partial<UsuarioAdmin> = {}): UsuarioAdmin {
  return {
    id,
    email: `usuario${id}@example.com`,
    nombre: `Usuario ${id}`,
    rol: 'OPERADOR',
    cliente: null,
    activo: true,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
    ...datos,
  }
}

const YO = usuario(1, { email: 'admin@example.com', nombre: 'Ana Admin', rol: 'ADMIN' })
const MARTA = usuario(2, { email: 'marta@example.com', nombre: 'Marta Gómez', rol: 'OPERADOR' })
const ZONA_NORTE = { id: 1, nombre: 'Zona Norte' }
const DONA_ROSA = { id: 7, nombre_fantasia: 'Almacén Doña Rosa', zona: ZONA_NORTE }
const ROSA = usuario(3, {
  email: 'rosa@example.com',
  nombre: 'Rosa Gómez',
  rol: 'CLIENTE',
  cliente: DONA_ROSA,
  activo: false,
})

function comercio(id: number, nombre: string): Cliente {
  return {
    id,
    razon_social: `${nombre} S.R.L.`,
    nombre_fantasia: nombre,
    cuit: '30-71234567-1',
    direccion: 'San Martín 450',
    localidad: 'Villa María',
    telefono: '0353 452-1234',
    zona: ZONA_NORTE,
    lista_precios: { id: 1, nombre: 'Minorista' },
    activo: true,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
  }
}

const COMERCIOS = [comercio(7, 'Almacén Doña Rosa'), comercio(8, 'Kiosco Pepe')]

function pagina(results: UsuarioAdmin[], extra: Partial<Paginado<UsuarioAdmin>> = {}) {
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

function renderPagina() {
  const auth: AuthContextValue = {
    usuario: { id: YO.id, email: YO.email, nombre: YO.nombre, rol: 'ADMIN', comercio: null },
    cargando: false,
    motivoSinSesion: 'sin-sesion',
    login: vi.fn(),
    logout: vi.fn(),
    actualizarUsuario: vi.fn(),
  }
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <AuthContext value={auth}>
        <UsuariosPage />
      </AuthContext>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

/** Tabla de escritorio (en celular se muestran tarjetas con los mismos datos). */
async function tabla() {
  return screen.findByRole('table', { name: 'Usuarios' })
}

function filaDe(tablaUsuarios: HTMLElement, email: string) {
  return within(tablaUsuarios).getByRole('cell', { name: email }).closest('tr')!
}

function ultimaLlamada() {
  return api.listarUsuarios.mock.calls.at(-1)![0]
}

beforeEach(() => {
  vi.clearAllMocks()
  api.listarUsuarios.mockResolvedValue(pagina([YO, MARTA, ROSA]))
  clientes.listarClientes.mockImplementation(async ({ search } = {}) => {
    const results = COMERCIOS.filter(
      (c) => !search || c.nombre_fantasia.toLowerCase().includes(search.toLowerCase()),
    )
    return { count: results.length, next: null, previous: null, results }
  })
})

describe('listado', () => {
  it('muestra nombre, email, rol y estado de cada usuario', async () => {
    renderPagina()
    const t = await tabla()

    const columnas = within(t)
      .getAllByRole('columnheader')
      .map((th) => th.textContent)
    expect(columnas).toEqual(['Nombre', 'Email', 'Rol', 'Comercio', 'Estado', 'Acciones'])

    const marta = filaDe(t, 'marta@example.com')
    expect(within(marta).getByText('Marta Gómez')).toBeInTheDocument()
    expect(within(marta).getByText('Operador')).toBeInTheDocument()
    expect(within(marta).getByText('Activo')).toBeInTheDocument()

    const rosa = filaDe(t, 'rosa@example.com')
    expect(within(rosa).getByText('Cliente')).toBeInTheDocument()
    expect(within(rosa).getByText('Almacén Doña Rosa')).toBeInTheDocument()
    expect(within(marta).getByText('Sin comercio')).toHaveClass('sr-only')
    expect(within(rosa).getByText('Inactivo')).toBeInTheDocument()
    expect(
      within(rosa).getByRole('button', { name: 'Activar rosa@example.com' }),
    ).toBeInTheDocument()

    expect(within(filaDe(t, 'admin@example.com')).getByText('(vos)')).toBeInTheDocument()
  })

  it('en celular muestra los mismos usuarios como tarjetas', async () => {
    renderPagina()
    await tabla()

    const tarjetas = within(screen.getByRole('list', { name: 'Usuarios' })).getAllByRole('listitem')
    expect(tarjetas).toHaveLength(3)
    expect(tarjetas[1]).toHaveTextContent('Marta Gómez')
    expect(tarjetas[1]).toHaveTextContent('Operador')
  })

  it('sin resultados muestra un mensaje', async () => {
    api.listarUsuarios.mockResolvedValue(pagina([]))
    renderPagina()

    expect(
      await screen.findByText('No hay usuarios que coincidan con la búsqueda.'),
    ).toBeInTheDocument()
  })

  it('si falla la carga muestra el error y permite reintentar', async () => {
    api.listarUsuarios.mockRejectedValueOnce(new AxiosError('Network Error', 'ERR_NETWORK', config))
    api.listarUsuarios.mockRejectedValueOnce(new AxiosError('Network Error', 'ERR_NETWORK', config))
    api.listarUsuarios.mockRejectedValueOnce(new AxiosError('Network Error', 'ERR_NETWORK', config))
    const user = renderPagina()

    const alerta = await screen.findByRole('alert', {}, { timeout: 5000 })
    expect(alerta).toHaveTextContent('No se pudo conectar con el servidor')
    expect(toast.error).not.toHaveBeenCalled()

    await user.click(within(alerta).getByRole('button', { name: 'Reintentar' }))
    expect(await tabla()).toBeInTheDocument()
  })
})

describe('busqueda, filtros y paginacion', () => {
  it('busca por nombre o email con debounce (una sola consulta al terminar de escribir)', async () => {
    const user = renderPagina()
    await tabla()
    api.listarUsuarios.mockClear()

    await user.type(screen.getByLabelText('Buscar'), 'marta')

    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ search: 'marta', page: 1 }))
    const busquedas = api.listarUsuarios.mock.calls.map(([f]) => f?.search)
    expect(busquedas).toEqual(['marta'])
  })

  it('filtra por rol y por estado', async () => {
    const user = renderPagina()
    await tabla()

    await user.selectOptions(screen.getByLabelText('Rol'), 'OPERADOR')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ rol: 'OPERADOR' }))

    await user.selectOptions(screen.getByLabelText('Estado'), 'inactivos')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ rol: 'OPERADOR', activo: false }))

    await user.selectOptions(screen.getByLabelText('Estado'), 'activos')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ activo: true }))

    await user.selectOptions(screen.getByLabelText('Rol'), '')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ rol: undefined, activo: true }))
  })

  it('pagina el listado y un filtro nuevo vuelve a la primera pagina', async () => {
    api.listarUsuarios.mockImplementation(async (f) =>
      f?.page === 2
        ? pagina([ROSA], { count: 21, previous: 'p1' })
        : pagina([YO, MARTA], { count: 21, next: 'p2' }),
    )
    const user = renderPagina()
    await tabla()

    expect(screen.getByText(/1–20 de 21 · Página 1 de 2/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Anterior' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Siguiente' }))

    expect(await screen.findByText(/21–21 de 21 · Página 2 de 2/)).toBeInTheDocument()
    expect(ultimaLlamada()).toMatchObject({ page: 2 })
    expect(screen.getByRole('button', { name: 'Siguiente' })).toBeDisabled()

    await user.selectOptions(screen.getByLabelText('Rol'), 'CLIENTE')
    await waitFor(() => expect(ultimaLlamada()).toMatchObject({ rol: 'CLIENTE', page: 1 }))
  })
})

describe('crear usuario', () => {
  async function abrirAlta(user: ReturnType<typeof userEvent.setup>) {
    await tabla()
    await user.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    return screen.getByRole('dialog', { name: 'Nuevo usuario' })
  }

  it('valida los campos con Zod antes de enviar', async () => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    expect(within(dialogo).getByLabelText('Email')).toHaveFocus()
    await user.type(within(dialogo).getByLabelText('Contraseña inicial'), 'corta')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear usuario' }))

    expect(await within(dialogo).findByText('Ingresá un email válido')).toBeInTheDocument()
    expect(within(dialogo).getByText('Ingresá el nombre')).toBeInTheDocument()
    expect(within(dialogo).getByLabelText('Rol')).toHaveAccessibleDescription('Elegí un rol')
    expect(
      within(dialogo).getByText('La contraseña debe tener al menos 8 caracteres'),
    ).toBeInTheDocument()
    expect(within(dialogo).getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true')
    expect(api.crearUsuario).not.toHaveBeenCalled()
  })

  it('muestra los errores del backend (400) debajo de cada campo', async () => {
    api.crearUsuario.mockRejectedValue(
      errorHttp(400, {
        email: ['Ya existe un usuario con este email.'],
        password: ['La contraseña es demasiado similar a la de email.'],
      }),
    )
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await user.type(within(dialogo).getByLabelText('Email'), 'marta@example.com')
    await user.type(within(dialogo).getByLabelText('Nombre'), 'Marta')
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'OPERADOR')
    await user.type(within(dialogo).getByLabelText('Contraseña inicial'), 'marta.example')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear usuario' }))

    expect(await within(dialogo).findByLabelText('Email')).toHaveAccessibleDescription(
      'Ya existe un usuario con este email.',
    )
    expect(within(dialogo).getByLabelText('Contraseña inicial')).toHaveAccessibleDescription(
      expect.stringContaining('La contraseña es demasiado similar a la de email.'),
    )
    expect(within(dialogo).queryByRole('alert')).not.toBeInTheDocument()
    expect(screen.getByRole('dialog', { name: 'Nuevo usuario' })).toBeInTheDocument()
    expect(toast.success).not.toHaveBeenCalled()
  })

  it('crea el usuario, avisa con un toast, cierra el modal y refresca el listado', async () => {
    api.crearUsuario.mockResolvedValue(usuario(9, { email: 'nuevo@example.com' }))
    const user = renderPagina()
    const dialogo = await abrirAlta(user)
    const consultasAntes = api.listarUsuarios.mock.calls.length

    await user.type(within(dialogo).getByLabelText('Email'), 'nuevo@example.com')
    await user.type(within(dialogo).getByLabelText('Nombre'), 'Nuevo Operador')
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'OPERADOR')
    await user.type(within(dialogo).getByLabelText('Contraseña inicial'), 'Deposito-2026')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear usuario' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.crearUsuario).toHaveBeenCalledWith({
      email: 'nuevo@example.com',
      nombre: 'Nuevo Operador',
      rol: 'OPERADOR',
      cliente: null,
      password: 'Deposito-2026',
    })
    expect(toast.success).toHaveBeenCalledWith(
      'Usuario nuevo@example.com creado.',
      expect.anything(),
    )
    expect(api.listarUsuarios.mock.calls.length).toBeGreaterThan(consultasAntes)
  })

  it('Cancelar y Escape cierran el modal sin crear', async () => {
    const user = renderPagina()
    await abrirAlta(user)

    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Nuevo usuario' })).toHaveFocus()

    await user.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    await user.click(screen.getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(api.crearUsuario).not.toHaveBeenCalled()
  })
})

describe('editar usuario', () => {
  it('edita nombre y rol; el email no se puede editar', async () => {
    api.editarUsuario.mockResolvedValue({ ...MARTA, nombre: 'Marta G.', rol: 'ADMIN' })
    const user = renderPagina()
    const t = await tabla()
    const consultasAntes = api.listarUsuarios.mock.calls.length

    await user.click(
      within(filaDe(t, 'marta@example.com')).getByRole('button', {
        name: 'Editar marta@example.com',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar usuario' })

    expect(within(dialogo).getByLabelText('Email')).toBeDisabled()
    expect(within(dialogo).getByLabelText('Email')).toHaveValue('marta@example.com')
    expect(within(dialogo).getByLabelText('Nombre')).toHaveValue('Marta Gómez')
    expect(within(dialogo).getByLabelText('Rol')).toHaveValue('OPERADOR')

    await user.clear(within(dialogo).getByLabelText('Nombre'))
    await user.type(within(dialogo).getByLabelText('Nombre'), 'Marta G.')
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'ADMIN')
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.editarUsuario).toHaveBeenCalledWith(2, {
      nombre: 'Marta G.',
      rol: 'ADMIN',
      cliente: null,
    })
    expect(toast.success).toHaveBeenCalledWith(
      'Cambios de marta@example.com guardados.',
      expect.anything(),
    )
    expect(api.listarUsuarios.mock.calls.length).toBeGreaterThan(consultasAntes)
  })

  it('no permite guardar un nombre vacio', async () => {
    const user = renderPagina()
    const t = await tabla()
    await user.click(
      within(filaDe(t, 'marta@example.com')).getByRole('button', { name: /^Editar/ }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar usuario' })

    await user.clear(within(dialogo).getByLabelText('Nombre'))
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    expect(await within(dialogo).findByText('Ingresá el nombre')).toBeInTheDocument()
    expect(api.editarUsuario).not.toHaveBeenCalled()
  })

  it('RN-15: quitarse el rol de Administrador muestra un mensaje claro', async () => {
    api.editarUsuario.mockRejectedValue(
      errorHttp(409, { codigo: 'RN-15', detalle: 'No podés quitarte el rol de Administrador.' }),
    )
    const user = renderPagina()
    const t = await tabla()
    await user.click(
      within(filaDe(t, 'admin@example.com')).getByRole('button', { name: /^Editar/ }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar usuario' })

    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'OPERADOR')
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    const alerta = await within(dialogo).findByRole('alert')
    expect(alerta).toHaveTextContent('No podés quitarte el rol de Administrador.')
    expect(alerta).toHaveTextContent('otro administrador puede hacerlo')
    expect(toast.error).not.toHaveBeenCalled()
    expect(toast.success).not.toHaveBeenCalled()
  })
})

describe('activar y desactivar', () => {
  it('desactiva despues de confirmar, con toast y refresco del listado', async () => {
    api.desactivarUsuario.mockResolvedValue({ ...MARTA, activo: false })
    const user = renderPagina()
    const t = await tabla()
    const consultasAntes = api.listarUsuarios.mock.calls.length

    await user.click(
      within(filaDe(t, 'marta@example.com')).getByRole('button', {
        name: 'Desactivar marta@example.com',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Desactivar usuario' })
    expect(dialogo).toHaveTextContent('no va a poder iniciar sesión')
    expect(api.desactivarUsuario).not.toHaveBeenCalled()

    await user.click(within(dialogo).getByRole('button', { name: 'Desactivar' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.desactivarUsuario).toHaveBeenCalledWith(2)
    expect(toast.success).toHaveBeenCalledWith(
      'Usuario marta@example.com desactivado.',
      expect.anything(),
    )
    expect(api.listarUsuarios.mock.calls.length).toBeGreaterThan(consultasAntes)
  })

  it('cancelar la confirmacion no desactiva', async () => {
    const user = renderPagina()
    const t = await tabla()

    await user.click(
      within(filaDe(t, 'marta@example.com')).getByRole('button', { name: /^Desactivar/ }),
    )
    await user.click(screen.getByRole('button', { name: 'Cancelar' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(api.desactivarUsuario).not.toHaveBeenCalled()
  })

  it('activa un usuario inactivo despues de confirmar', async () => {
    api.activarUsuario.mockResolvedValue({ ...ROSA, activo: true })
    const user = renderPagina()
    const t = await tabla()

    await user.click(
      within(filaDe(t, 'rosa@example.com')).getByRole('button', { name: /^Activar/ }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Activar usuario' })
    await user.click(within(dialogo).getByRole('button', { name: 'Activar' }))

    await waitFor(() => expect(api.activarUsuario).toHaveBeenCalledWith(3))
    expect(toast.success).toHaveBeenCalledWith(
      'Usuario rosa@example.com activado.',
      expect.anything(),
    )
  })

  it('RN-15: desactivarse a si mismo muestra un mensaje claro y no cierra el dialogo', async () => {
    api.desactivarUsuario.mockRejectedValue(
      errorHttp(409, { codigo: 'RN-15', detalle: 'No podés desactivar tu propio usuario.' }),
    )
    const user = renderPagina()
    const t = await tabla()

    await user.click(
      within(filaDe(t, 'admin@example.com')).getByRole('button', { name: /^Desactivar/ }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Desactivar usuario' })
    await user.click(within(dialogo).getByRole('button', { name: 'Desactivar' }))

    const alerta = await within(dialogo).findByRole('alert')
    expect(alerta).toHaveTextContent('No podés desactivar tu propio usuario.')
    expect(alerta).toHaveTextContent('Así evitamos que pierdas el acceso por error')
    expect(within(dialogo).getByRole('button', { name: 'Cerrar' })).toBeInTheDocument()
    expect(toast.error).not.toHaveBeenCalled()
    expect(toast.success).not.toHaveBeenCalled()
  })
})

describe('comercio del usuario Cliente (HU-03)', () => {
  async function abrirAlta(user: ReturnType<typeof userEvent.setup>) {
    await tabla()
    await user.click(screen.getByRole('button', { name: 'Nuevo usuario' }))
    return screen.getByRole('dialog', { name: 'Nuevo usuario' })
  }

  it('el selector de comercio solo aparece con el rol Cliente', async () => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    expect(within(dialogo).queryByLabelText('Comercio')).not.toBeInTheDocument()
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'CLIENTE')
    expect(within(dialogo).getByLabelText('Comercio')).toBeInTheDocument()
    expect(within(dialogo).getByLabelText('Buscar comercio')).toBeInTheDocument()
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'OPERADOR')
    expect(within(dialogo).queryByLabelText('Comercio')).not.toBeInTheDocument()
  })

  it('pide solo comercios activos y busca con debounce', async () => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'CLIENTE')
    await within(dialogo).findByRole('option', { name: 'Kiosco Pepe · Zona Norte' })
    expect(clientes.listarClientes).toHaveBeenLastCalledWith({ search: undefined, activo: true })
    clientes.listarClientes.mockClear()

    await user.type(within(dialogo).getByLabelText('Buscar comercio'), 'rosa')

    await waitFor(() =>
      expect(
        within(dialogo).queryByRole('option', { name: /Kiosco Pepe/ }),
      ).not.toBeInTheDocument(),
    )
    expect(clientes.listarClientes).toHaveBeenCalledTimes(1)
    expect(clientes.listarClientes).toHaveBeenCalledWith({ search: 'rosa', activo: true })
  })

  it('un Cliente sin comercio no se puede crear (Zod)', async () => {
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await user.type(within(dialogo).getByLabelText('Email'), 'rosa2@example.com')
    await user.type(within(dialogo).getByLabelText('Nombre'), 'Rosa')
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'CLIENTE')
    await user.type(within(dialogo).getByLabelText('Contraseña inicial'), 'Almacen-2026')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear usuario' }))

    expect(await within(dialogo).findByLabelText('Comercio')).toHaveAccessibleDescription(
      'Elegí el comercio del usuario',
    )
    expect(api.crearUsuario).not.toHaveBeenCalled()
  })

  it('crea un Cliente con su comercio', async () => {
    api.crearUsuario.mockResolvedValue(usuario(9, { rol: 'CLIENTE', cliente: DONA_ROSA }))
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await user.type(within(dialogo).getByLabelText('Email'), 'rosa2@example.com')
    await user.type(within(dialogo).getByLabelText('Nombre'), 'Rosa')
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'CLIENTE')
    await within(dialogo).findByRole('option', { name: 'Almacén Doña Rosa · Zona Norte' })
    await user.selectOptions(within(dialogo).getByLabelText('Comercio'), '7')
    await user.type(within(dialogo).getByLabelText('Contraseña inicial'), 'Almacen-2026')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear usuario' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.crearUsuario).toHaveBeenCalledWith({
      email: 'rosa2@example.com',
      nombre: 'Rosa',
      rol: 'CLIENTE',
      cliente: 7,
      password: 'Almacen-2026',
    })
  })

  it('el error del backend sobre el comercio aparece debajo del selector', async () => {
    api.crearUsuario.mockRejectedValue(
      errorHttp(400, {
        cliente: ['El comercio Kiosco Pepe está inactivo: elegí un comercio activo.'],
      }),
    )
    const user = renderPagina()
    const dialogo = await abrirAlta(user)

    await user.type(within(dialogo).getByLabelText('Email'), 'pepe@example.com')
    await user.type(within(dialogo).getByLabelText('Nombre'), 'Pepe')
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'CLIENTE')
    await within(dialogo).findByRole('option', { name: 'Kiosco Pepe · Zona Norte' })
    await user.selectOptions(within(dialogo).getByLabelText('Comercio'), '8')
    await user.type(within(dialogo).getByLabelText('Contraseña inicial'), 'Almacen-2026')
    await user.click(within(dialogo).getByRole('button', { name: 'Crear usuario' }))

    expect(await within(dialogo).findByLabelText('Comercio')).toHaveAccessibleDescription(
      'El comercio Kiosco Pepe está inactivo: elegí un comercio activo.',
    )
    expect(within(dialogo).queryByRole('alert')).not.toBeInTheDocument()
  })

  it('al editar un Cliente muestra su comercio y al pasarlo a Operador lo desvincula', async () => {
    api.editarUsuario.mockResolvedValue({ ...ROSA, rol: 'OPERADOR', cliente: null })
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'rosa@example.com')).getByRole('button', {
        name: 'Editar rosa@example.com',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar usuario' })

    expect(within(dialogo).getByLabelText('Comercio')).toHaveDisplayValue(
      'Almacén Doña Rosa · Zona Norte',
    )
    await user.selectOptions(within(dialogo).getByLabelText('Rol'), 'OPERADOR')
    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() =>
      expect(api.editarUsuario).toHaveBeenCalledWith(3, {
        nombre: 'Rosa Gómez',
        rol: 'OPERADOR',
        cliente: null,
      }),
    )
  })

  it('al editar se conserva el comercio actual aunque la busqueda no lo traiga', async () => {
    api.editarUsuario.mockResolvedValue(ROSA)
    clientes.listarClientes.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
    const user = renderPagina()
    await user.click(
      within(filaDe(await tabla(), 'rosa@example.com')).getByRole('button', {
        name: 'Editar rosa@example.com',
      }),
    )
    const dialogo = screen.getByRole('dialog', { name: 'Editar usuario' })

    await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() =>
      expect(api.editarUsuario).toHaveBeenCalledWith(3, {
        nombre: 'Rosa Gómez',
        rol: 'CLIENTE',
        cliente: 7,
      }),
    )
  })
})
