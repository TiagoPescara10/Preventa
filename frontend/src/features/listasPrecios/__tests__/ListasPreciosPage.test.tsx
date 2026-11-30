import { QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { createMemoryRouter, Link, Outlet, RouterProvider } from 'react-router'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import * as listasApi from '../../../api/listasPrecios'
import { crearQueryClient } from '../../../lib/queryClient'
import type { Paginado } from '../../../types/api'
import type { ListaPrecios, PrecioDeLista, Producto } from '../../../types/catalogo'
import { ListasPreciosPage } from '../ListasPreciosPage'

vi.mock('../../../api/listasPrecios', () => ({
  listarListas: vi.fn(),
  obtenerLista: vi.fn(),
  crearLista: vi.fn(),
  editarLista: vi.fn(),
  activarLista: vi.fn(),
  desactivarLista: vi.fn(),
  listarPrecios: vi.fn(),
  guardarPrecios: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() } }))

const api = vi.mocked(listasApi)

function lista(id: number, nombre: string, activo = true): ListaPrecios {
  return {
    id,
    nombre,
    activo,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
  }
}

const MINORISTA = lista(1, 'Minorista')
const MAYORISTA = lista(2, 'Mayorista', false)

function producto(id: number, nombre: string, codigo: string): Producto {
  return {
    id,
    codigo,
    nombre,
    presentacion: 'Bulto x10',
    categoria: { id: 1, nombre: 'Almacén' },
    stock_disponible: 10,
    activo: true,
    creado_en: '2026-11-01T10:00:00-03:00',
    actualizado_en: '2026-11-01T10:00:00-03:00',
  }
}

const YERBA: PrecioDeLista = { producto: producto(11, 'Yerba 1kg', 'YER-1'), precio: '38500.00' }
const AZUCAR: PrecioDeLista = { producto: producto(12, 'Azúcar 1kg', 'AZU-1'), precio: null }
const ACEITE: PrecioDeLista = { producto: producto(13, 'Aceite 900ml', 'ACE-1'), precio: '2000.00' }

function pagina(results: PrecioDeLista[], extra: Partial<Paginado<PrecioDeLista>> = {}) {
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

/** Router de datos (useBlocker lo necesita), con un link a otra pantalla. */
function renderPagina(ruta = '/listas-precios') {
  const router = createMemoryRouter(
    [
      {
        element: (
          <>
            <Link to="/otra">Ir a otra pantalla</Link>
            <Outlet />
          </>
        ),
        children: [
          { path: '/listas-precios', element: <ListasPreciosPage /> },
          { path: '/otra', element: <p>Otra pantalla</p> },
        ],
      },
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

const RUTA_PRECIOS = '/listas-precios?lista=1'

async function tablaPrecios() {
  return screen.findByRole('table', { name: 'Precios de la lista Minorista' })
}

function input(t: HTMLElement, nombre: string) {
  return within(t).getByRole('textbox', { name: `Precio de ${nombre}` })
}

function filaDe(t: HTMLElement, nombre: string) {
  return within(t).getByText(nombre).closest('tr')!
}

function barra() {
  return screen.getByText(/sin guardar|Sin cambios/).parentElement!.parentElement!
}

async function escribir(
  user: ReturnType<typeof userEvent.setup>,
  campo: HTMLElement,
  texto: string,
) {
  await user.clear(campo)
  if (texto) await user.type(campo, texto)
}

beforeEach(() => {
  vi.clearAllMocks()
  api.listarListas.mockImplementation(async ({ activo } = {}) =>
    [MAYORISTA, MINORISTA].filter((l) => activo === undefined || l.activo === activo),
  )
  api.obtenerLista.mockResolvedValue(MINORISTA)
  api.listarPrecios.mockResolvedValue(pagina([YERBA, AZUCAR, ACEITE]))
})

// =================================================================================

describe('listado de listas', () => {
  it('muestra las listas con su estado y filtra', async () => {
    const { user } = renderPagina()
    const t = await screen.findByRole('table', { name: 'Listas de precios' })

    expect(within(t).getByText('Minorista').closest('tr')).toHaveTextContent('Activa')
    expect(within(t).getByText('Mayorista').closest('tr')).toHaveTextContent('Inactiva')

    await user.selectOptions(screen.getByLabelText('Estado'), 'activas')
    await waitFor(() => expect(api.listarListas).toHaveBeenLastCalledWith({ activo: true }))
  })

  it('en celular muestra tarjetas', async () => {
    renderPagina()
    const ul = await screen.findByRole('list', { name: 'Listas de precios' })
    expect(within(ul).getAllByRole('listitem')).toHaveLength(2)
  })

  it('crea una lista y valida el nombre', async () => {
    api.crearLista.mockResolvedValue(lista(9, 'Kioscos'))
    const { user } = renderPagina()
    await screen.findByRole('table', { name: 'Listas de precios' })

    await user.click(screen.getByRole('button', { name: 'Nueva lista' }))
    const d = within(screen.getByRole('dialog'))
    await user.click(d.getByRole('button', { name: 'Crear lista' }))
    expect(await d.findByText('Ingresá el nombre de la lista')).toBeInTheDocument()

    await user.type(d.getByLabelText('Nombre'), 'Kioscos')
    await user.click(d.getByRole('button', { name: 'Crear lista' }))

    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(api.crearLista).toHaveBeenCalledWith({ nombre: 'Kioscos' })
    expect(toast.success).toHaveBeenCalledWith('Lista Kioscos creada.', expect.anything())
  })

  it('edita el nombre y muestra el repetido debajo del campo', async () => {
    api.editarLista.mockRejectedValue(
      errorHttp(400, { nombre: ['Ya existe una lista de precios con este nombre.'] }),
    )
    const { user } = renderPagina()
    const t = await screen.findByRole('table', { name: 'Listas de precios' })

    await user.click(within(t).getByRole('button', { name: 'Editar Minorista' }))
    const d = within(screen.getByRole('dialog'))
    expect(d.getByLabelText('Nombre')).toHaveValue('Minorista')
    await escribir(user, d.getByLabelText('Nombre'), 'mayorista')
    await user.click(d.getByRole('button', { name: 'Guardar cambios' }))

    expect(
      await d.findByText('Ya existe una lista de precios con este nombre.'),
    ).toBeInTheDocument()
    expect(api.editarLista).toHaveBeenCalledWith(1, { nombre: 'mayorista' })
  })

  it('el 409 al desactivar dice a cuántos clientes activos está asignada', async () => {
    const detalle =
      'No se puede desactivar la lista Minorista: está asignada a 2 cliente(s) activo(s). Asignales otra lista o desactivalos primero.'
    api.desactivarLista.mockRejectedValue(errorHttp(409, { codigo: 'RN-09', detalle }))
    const { user } = renderPagina()
    const t = await screen.findByRole('table', { name: 'Listas de precios' })

    await user.click(within(t).getByRole('button', { name: 'Desactivar Minorista' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Desactivar' }))

    expect(await within(screen.getByRole('dialog')).findByRole('alert')).toHaveTextContent(
      'está asignada a 2 cliente(s) activo(s)',
    )
  })

  it('activa una lista inactiva', async () => {
    api.activarLista.mockResolvedValue({ ...MAYORISTA, activo: true })
    const { user } = renderPagina()
    const t = await screen.findByRole('table', { name: 'Listas de precios' })

    await user.click(within(t).getByRole('button', { name: 'Activar Mayorista' }))
    await user.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Activar' }))

    await waitFor(() => expect(api.activarLista).toHaveBeenCalledWith(2))
    expect(toast.success).toHaveBeenCalledWith('Lista Mayorista activada.', expect.anything())
  })

  it('"Precios" abre la tabla de precios de la lista (en la URL)', async () => {
    const { user, router } = renderPagina()
    const t = await screen.findByRole('table', { name: 'Listas de precios' })

    await user.click(within(t).getByRole('button', { name: 'Precios de Minorista' }))

    expect(await tablaPrecios()).toBeInTheDocument()
    expect(router.state.location.search).toBe('?lista=1')
    expect(api.listarPrecios).toHaveBeenCalledWith(1, { page: 1 })
  })
})

// =================================================================================

describe('tabla de precios', () => {
  it('muestra todos los productos con su precio (vacío si no está en la lista)', async () => {
    renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    expect(screen.getByRole('heading', { name: 'Precios · Minorista' })).toBeInTheDocument()
    expect(input(t, 'Yerba 1kg')).toHaveValue('38.500,00')
    expect(input(t, 'Azúcar 1kg')).toHaveValue('')
    expect(input(t, 'Azúcar 1kg')).toHaveAttribute('placeholder', 'Sin precio')
    expect(barra()).toHaveTextContent('Sin cambios')
    expect(screen.getByRole('button', { name: 'Guardar cambios' })).toBeDisabled()
  })

  it('en celular cada producto es una tarjeta con su input', async () => {
    renderPagina(RUTA_PRECIOS)
    const ul = await screen.findByRole('list', { name: 'Precios de la lista Minorista' })

    const tarjetas = within(ul).getAllByRole('listitem')
    expect(tarjetas).toHaveLength(3)
    expect(within(tarjetas[0]).getByRole('textbox', { name: 'Precio de Yerba 1kg' })).toHaveValue(
      '38.500,00',
    )
  })

  it('busca con debounce y filtra con precio / sin precio', async () => {
    const { user } = renderPagina(RUTA_PRECIOS)
    await tablaPrecios()
    api.listarPrecios.mockClear()

    await user.type(screen.getByLabelText('Buscar producto'), 'yer')
    await waitFor(() => expect(api.listarPrecios).toHaveBeenCalledTimes(1))
    expect(api.listarPrecios).toHaveBeenLastCalledWith(1, {
      search: 'yer',
      con_precio: undefined,
      page: 1,
    })

    await user.selectOptions(screen.getByLabelText('Mostrar'), 'sin')
    await waitFor(() =>
      expect(api.listarPrecios).toHaveBeenLastCalledWith(1, {
        search: 'yer',
        con_precio: false,
        page: 1,
      }),
    )
  })

  it('marca las filas modificadas y cuenta los cambios (el mismo precio no cuenta)', async () => {
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    await escribir(user, input(t, 'Yerba 1kg'), '38500') // igual al guardado
    expect(barra()).toHaveTextContent('Sin cambios')

    await escribir(user, input(t, 'Yerba 1kg'), '41000,50')
    await escribir(user, input(t, 'Aceite 900ml'), '')

    expect(barra()).toHaveTextContent('2 cambios sin guardar')
    expect(filaDe(t, 'Yerba 1kg')).toHaveAttribute('data-modificado', 'true')
    expect(within(filaDe(t, 'Yerba 1kg')).getByText('Modificado')).toBeInTheDocument()
    expect(filaDe(t, 'Azúcar 1kg')).not.toHaveAttribute('data-modificado')
    expect(input(t, 'Aceite 900ml')).toHaveAccessibleDescription('Se quita de la lista al guardar.')
  })

  it('"Descartar" vuelve a los precios guardados', async () => {
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    await escribir(user, input(t, 'Yerba 1kg'), '1')
    await user.click(screen.getByRole('button', { name: 'Descartar' }))

    expect(input(t, 'Yerba 1kg')).toHaveValue('38.500,00')
    expect(barra()).toHaveTextContent('Sin cambios')
  })
})

describe('guardar cambios (edición masiva)', () => {
  it('manda todos los cambios juntos: coma decimal, nuevo precio y vacío = quitar', async () => {
    api.guardarPrecios.mockResolvedValue({ guardados: 2, quitados: 1 })
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    await escribir(user, input(t, 'Aceite 900ml'), '')
    await escribir(user, input(t, 'Yerba 1kg'), '41000,5')
    await escribir(user, input(t, 'Azúcar 1kg'), '1200')
    await user.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() => expect(api.guardarPrecios).toHaveBeenCalledTimes(1))
    // En el orden de las filas.
    expect(api.guardarPrecios).toHaveBeenCalledWith(1, [
      { producto: 11, precio: '41000.50' },
      { producto: 12, precio: '1200.00' },
      { producto: 13, precio: null },
    ])
    expect(toast.success).toHaveBeenCalledWith(
      '2 precios guardados y 1 producto quitado.',
      expect.anything(),
    )
    await waitFor(() => expect(barra()).toHaveTextContent('Sin cambios'))
    expect(api.listarPrecios.mock.calls.length).toBeGreaterThan(1) // refresca la tabla
  })

  it('acepta el formato argentino: punto de miles, coma decimal y punto con 1-2 dígitos', async () => {
    api.guardarPrecios.mockResolvedValue({ guardados: 3, quitados: 0 })
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    expect(
      screen.getByText(/punto para los miles y coma para los centavos \(por ejemplo 38\.500,50\)/),
    ).toBeInTheDocument()
    await escribir(user, input(t, 'Yerba 1kg'), '41.000,50')
    await escribir(user, input(t, 'Azúcar 1kg'), '1.250.000')
    await escribir(user, input(t, 'Aceite 900ml'), '2100.5')
    await user.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    await waitFor(() =>
      expect(api.guardarPrecios).toHaveBeenCalledWith(1, [
        { producto: 11, precio: '41000.50' },
        { producto: 12, precio: '1250000.00' },
        { producto: 13, precio: '2100.50' },
      ]),
    )
  })

  it('"38.500" en un producto que ya vale 38500 no es un cambio', async () => {
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    await escribir(user, input(t, 'Yerba 1kg'), '38.500')

    expect(barra()).toHaveTextContent('Sin cambios')
  })

  it('un formato ambiguo (coma seguida de 3 dígitos) se marca como inválido', async () => {
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    await escribir(user, input(t, 'Azúcar 1kg'), '1,250')

    expect(input(t, 'Azúcar 1kg')).toHaveAttribute('aria-invalid', 'true')
    expect(input(t, 'Azúcar 1kg')).toHaveAccessibleDescription(
      'Ingresá un precio válido: punto para los miles y coma para los centavos (por ejemplo 38.500 o 38.500,50).',
    )
  })

  it('un precio inválido se marca en su fila y no se manda nada', async () => {
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    await escribir(user, input(t, 'Yerba 1kg'), '41000')
    await escribir(user, input(t, 'Azúcar 1kg'), '0')
    expect(input(t, 'Azúcar 1kg')).toHaveAttribute('aria-invalid', 'true')
    expect(input(t, 'Azúcar 1kg')).toHaveAccessibleDescription('El precio tiene que ser mayor a 0.')

    await user.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    expect(await screen.findByText('Corregí los precios marcados antes de guardar.')).toBeVisible()
    expect(api.guardarPrecios).not.toHaveBeenCalled()
  })

  it('el 400 del backend se marca en la fila del ítem que falló (por posición)', async () => {
    api.guardarPrecios.mockRejectedValue(
      errorHttp(400, { precios: { '1': { precio: ['El precio es demasiado grande.'] } } }),
    )
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    await escribir(user, input(t, 'Yerba 1kg'), '41000')
    await escribir(user, input(t, 'Aceite 900ml'), '9999999999')
    await user.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    // Se mandaron [Yerba, Aceite]: la posición 1 es Aceite.
    await waitFor(() =>
      expect(input(t, 'Aceite 900ml')).toHaveAccessibleDescription(
        'El precio es demasiado grande.',
      ),
    )
    expect(input(t, 'Aceite 900ml')).toHaveAttribute('aria-invalid', 'true')
    expect(input(t, 'Yerba 1kg')).not.toHaveAttribute('aria-invalid')
    expect(screen.getByText('Hay 1 precio con error. No se guardó ningún cambio.')).toBeVisible()
    // Los cambios siguen ahí para corregirlos.
    expect(barra()).toHaveTextContent('2 cambios sin guardar')

    // Al corregir la fila, se va su error.
    await escribir(user, input(t, 'Aceite 900ml'), '2100')
    expect(input(t, 'Aceite 900ml')).not.toHaveAttribute('aria-invalid')
  })

  it('un error que no es por ítem se muestra como mensaje general', async () => {
    api.guardarPrecios.mockRejectedValue(errorHttp(500))
    const { user } = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()

    await escribir(user, input(t, 'Yerba 1kg'), '41000')
    await user.click(screen.getByRole('button', { name: 'Guardar cambios' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('Ocurrió un error en el servidor')
    expect(barra()).toHaveTextContent('1 cambio sin guardar')
  })
})

describe('aviso de cambios sin guardar', () => {
  async function conUnCambio() {
    const r = renderPagina(RUTA_PRECIOS)
    const t = await tablaPrecios()
    await escribir(r.user, input(t, 'Yerba 1kg'), '41000')
    return { ...r, t }
  }

  it('al cambiar de página: "Seguir editando" se queda; "Descartar" cambia y pierde los cambios', async () => {
    api.listarPrecios.mockResolvedValue(
      pagina([YERBA, AZUCAR, ACEITE], { count: 45, next: 'http://x/?page=2' }),
    )
    const { user, t } = await conUnCambio()
    api.listarPrecios.mockClear()

    await user.click(screen.getByRole('button', { name: 'Siguiente' }))
    const aviso = screen.getByRole('dialog', { name: 'Cambios sin guardar' })
    expect(aviso).toHaveTextContent('Tenés 1 cambio sin guardar')

    await user.click(within(aviso).getByRole('button', { name: 'Cancelar' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(api.listarPrecios).not.toHaveBeenCalled()
    expect(input(t, 'Yerba 1kg')).toHaveValue('41000')

    await user.click(screen.getByRole('button', { name: 'Siguiente' }))
    await user.click(screen.getByRole('button', { name: 'Descartar cambios' }))

    await waitFor(() => expect(api.listarPrecios).toHaveBeenLastCalledWith(1, { page: 2 }))
    expect(barra()).toHaveTextContent('Sin cambios')
  })

  it('al cambiar el filtro o escribir en la búsqueda', async () => {
    const { user } = await conUnCambio()

    await user.selectOptions(screen.getByLabelText('Mostrar'), 'con')
    expect(screen.getByRole('dialog', { name: 'Cambios sin guardar' })).toBeInTheDocument()
    expect(screen.getByLabelText('Mostrar')).toHaveValue('')
    await user.click(screen.getByRole('button', { name: 'Cancelar' }))

    await user.type(screen.getByLabelText('Buscar producto'), 'a')
    expect(screen.getByRole('dialog', { name: 'Cambios sin guardar' })).toBeInTheDocument()
    expect(screen.getByLabelText('Buscar producto')).toHaveValue('')
    await user.click(screen.getByRole('button', { name: 'Descartar cambios' }))
    expect(screen.getByLabelText('Buscar producto')).toHaveValue('a')
  })

  it('sin cambios no pregunta', async () => {
    const { user } = renderPagina(RUTA_PRECIOS)
    await tablaPrecios()

    await user.selectOptions(screen.getByLabelText('Mostrar'), 'con')

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    await waitFor(() =>
      expect(api.listarPrecios).toHaveBeenLastCalledWith(1, { con_precio: true, page: 1 }),
    )
  })

  it('al ir a otra pantalla (useBlocker)', async () => {
    const { user, router } = await conUnCambio()

    await user.click(screen.getByRole('link', { name: 'Ir a otra pantalla' }))
    const aviso = screen.getByRole('dialog', { name: 'Cambios sin guardar' })
    await user.click(within(aviso).getByRole('button', { name: 'Cancelar' }))
    expect(router.state.location.pathname).toBe('/listas-precios')
    expect(screen.getByText('1 cambio sin guardar')).toBeInTheDocument()

    await user.click(screen.getByRole('link', { name: 'Ir a otra pantalla' }))
    await user.click(screen.getByRole('button', { name: 'Descartar cambios' }))

    expect(await screen.findByText('Otra pantalla')).toBeInTheDocument()
  })

  it('al volver al listado de listas', async () => {
    const { user, router } = await conUnCambio()

    await user.click(screen.getByRole('button', { name: '← Listas de precios' }))
    await user.click(screen.getByRole('button', { name: 'Descartar cambios' }))

    expect(await screen.findByRole('table', { name: 'Listas de precios' })).toBeInTheDocument()
    expect(router.state.location.search).toBe('')
  })

  it('al cerrar o recargar la pestaña (beforeunload) solo si hay cambios', async () => {
    const { user, t } = await conUnCambio()

    const evento = new Event('beforeunload', { cancelable: true })
    act(() => void window.dispatchEvent(evento))
    expect(evento.defaultPrevented).toBe(true)

    await user.click(screen.getByRole('button', { name: 'Descartar' }))
    expect(input(t, 'Yerba 1kg')).toHaveValue('38.500,00')
    const otro = new Event('beforeunload', { cancelable: true })
    fireEvent(window, otro)
    expect(otro.defaultPrevented).toBe(false)
  })
})
