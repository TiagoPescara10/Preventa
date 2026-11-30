import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as authApi from '../../../api/auth'
import * as usuariosApi from '../../../api/usuarios'
import { crearQueryClient } from '../../../lib/queryClient'
import { rutas } from '../../../routes/router'
import type { UsuarioAdmin } from '../../../types/usuario'
import { AuthProvider } from '../../auth/AuthProvider'

vi.mock('../../../api/auth', () => ({
  login: vi.fn(),
  logout: vi.fn(),
  refresh: vi.fn(),
  me: vi.fn(),
}))
vi.mock('../../../api/client', () => ({ onSesionExpirada: () => () => {} }))
vi.mock('../../../api/usuarios', () => ({
  listarUsuarios: vi.fn(),
  crearUsuario: vi.fn(),
  editarUsuario: vi.fn(),
  activarUsuario: vi.fn(),
  desactivarUsuario: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const auth = vi.mocked(authApi)
const usuarios = vi.mocked(usuariosApi)

const FECHA = '2026-11-01T10:00:00-03:00'
const YO: UsuarioAdmin = {
  id: 1,
  email: 'admin@example.com',
  nombre: 'Ana Admin',
  rol: 'ADMIN',
  cliente: null,
  activo: true,
  creado_en: FECHA,
  actualizado_en: FECHA,
}
const MARTA: UsuarioAdmin = {
  ...YO,
  id: 2,
  email: 'marta@example.com',
  nombre: 'Marta Gómez',
  rol: 'OPERADOR',
}

/** App completa (AuthProvider real + router) con el admin logueado en /usuarios. */
async function renderApp() {
  auth.refresh.mockResolvedValue('access')
  auth.me.mockResolvedValue({
    id: YO.id,
    email: YO.email,
    nombre: YO.nombre,
    rol: YO.rol,
    comercio: null,
  })
  usuarios.listarUsuarios.mockResolvedValue({
    count: 2,
    next: null,
    previous: null,
    results: [YO, MARTA],
  })
  render(
    <QueryClientProvider client={crearQueryClient()}>
      <AuthProvider>
        <RouterProvider router={createMemoryRouter(rutas, { initialEntries: ['/usuarios'] })} />
      </AuthProvider>
    </QueryClientProvider>,
  )
  const tabla = await screen.findByRole('table', { name: 'Usuarios' })
  return { user: userEvent.setup(), tabla }
}

async function editarNombre(
  user: ReturnType<typeof userEvent.setup>,
  email: string,
  nombre: string,
) {
  const tabla = screen.getByRole('table', { name: 'Usuarios' })
  await user.click(within(tabla).getByRole('button', { name: `Editar ${email}` }))
  const dialogo = screen.getByRole('dialog', { name: 'Editar usuario' })
  await user.clear(within(dialogo).getByLabelText('Nombre'))
  await user.type(within(dialogo).getByLabelText('Nombre'), nombre)
  await user.click(within(dialogo).getByRole('button', { name: 'Guardar cambios' }))
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
}

beforeEach(() => {
  vi.clearAllMocks()
})

describe('usuario de la sesion despues de editar', () => {
  it('si el admin se edita a si mismo, el encabezado muestra el nombre nuevo sin recargar', async () => {
    usuarios.editarUsuario.mockResolvedValue({ ...YO, nombre: 'Ana María Admin' })
    const { user } = await renderApp()
    const encabezado = screen.getByRole('banner')
    expect(within(encabezado).getByText('Ana Admin')).toBeInTheDocument()

    await editarNombre(user, YO.email, 'Ana María Admin')

    expect(await within(encabezado).findByText('Ana María Admin')).toBeInTheDocument()
    expect(within(encabezado).queryByText('Ana Admin')).not.toBeInTheDocument()
    expect(within(encabezado).getByText('Administrador')).toBeInTheDocument()
    // No se volvió a pedir la sesión al backend: se actualizó en memoria.
    expect(auth.me).toHaveBeenCalledTimes(1)
  })

  it('editar a otro usuario no cambia el usuario de la sesion', async () => {
    usuarios.editarUsuario.mockResolvedValue({ ...MARTA, nombre: 'Marta G.' })
    const { user } = await renderApp()
    const encabezado = screen.getByRole('banner')

    await editarNombre(user, MARTA.email, 'Marta G.')

    expect(usuarios.editarUsuario).toHaveBeenCalledWith(2, {
      nombre: 'Marta G.',
      rol: 'OPERADOR',
      cliente: null,
    })
    expect(within(encabezado).getByText('Ana Admin')).toBeInTheDocument()
    expect(within(encabezado).queryByText('Marta G.')).not.toBeInTheDocument()
  })
})
