import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { EtiquetaEstado } from '../../components/ui/EtiquetaEstado'
import { Paginacion } from '../../components/ui/Paginacion'
import { Spinner } from '../../components/ui/Spinner'
import { useAuth } from '../../hooks/useAuth'
import { useDebounce } from '../../hooks/useDebounce'
import { usePaginaSegunFiltros } from '../../hooks/usePaginaSegunFiltros'
import { traducirError } from '../../lib/errores'
import type { Cliente } from '../../types/cliente'
import { useListasPrecios } from '../listasPrecios/queries'
import { useZonas } from '../zonas/queries'
import { ConfirmarEstadoCliente } from './ConfirmarEstadoCliente'
import { DetalleCliente } from './DetalleCliente'
import { ModalCliente } from './FormularioCliente'
import { useClientes } from './queries'

const TAMANIO_PAGINA = 20

type FiltroEstado = '' | 'activos' | 'inactivos'

type Dialogo =
  | { tipo: 'crear' }
  | { tipo: 'ver'; cliente: Cliente }
  | { tipo: 'editar'; cliente: Cliente }
  | { tipo: 'estado'; cliente: Cliente }
  | null

function Acciones({
  cliente,
  puedeEditar,
  abrir,
}: {
  cliente: Cliente
  puedeEditar: boolean
  abrir: (dialogo: Dialogo) => void
}) {
  // El aria-label empieza con el texto visible y suma a qué comercio afecta.
  const accion = cliente.activo ? 'Desactivar' : 'Activar'
  const nombre = cliente.nombre_fantasia
  const boton = 'px-3 py-1.5'
  return (
    <div className="flex flex-wrap gap-2">
      <Button
        variante="secundario"
        className={boton}
        aria-label={`Ver ${nombre}`}
        onClick={() => abrir({ tipo: 'ver', cliente })}
      >
        Ver
      </Button>
      {puedeEditar && (
        <>
          <Button
            variante="secundario"
            className={boton}
            aria-label={`Editar ${nombre}`}
            onClick={() => abrir({ tipo: 'editar', cliente })}
          >
            Editar
          </Button>
          <Button
            variante="secundario"
            className={boton}
            aria-label={`${accion} ${nombre}`}
            onClick={() => abrir({ tipo: 'estado', cliente })}
          >
            {accion}
          </Button>
        </>
      )}
    </div>
  )
}

/**
 * Clientes (comercios). ADMIN: listado, alta, edición y activación. OPERADOR: el mismo
 * listado y el detalle, sin acciones de escritura (el backend también le da 403).
 */
export function ClientesPage() {
  const { usuario } = useAuth()
  const puedeEditar = usuario?.rol === 'ADMIN'
  const [busqueda, setBusqueda] = useState('')
  const [zona, setZona] = useState('')
  const [lista, setLista] = useState('')
  const [estado, setEstado] = useState<FiltroEstado>('')
  const [dialogo, setDialogo] = useState<Dialogo>(null)

  const busquedaDemorada = useDebounce(busqueda, 300)
  const [pagina, setPagina] = usePaginaSegunFiltros(
    `${busquedaDemorada}|${zona}|${lista}|${estado}`,
  )
  const zonas = useZonas({})
  // Las listas solo las ve ADMIN (el backend le da 403 al OPERADOR): sin filtro para él.
  const listas = useListasPrecios({}, { habilitada: puedeEditar })

  const consulta = useClientes({
    search: busquedaDemorada || undefined,
    zona: zona ? Number(zona) : undefined,
    lista_precios: lista ? Number(lista) : undefined,
    activo: estado === '' ? undefined : estado === 'activos',
    page: pagina,
  })

  // Si la página quedó vacía (por ejemplo, al desactivar el último de la página con el
  // filtro "Activos"), el backend responde 404: se vuelve a la página anterior.
  const paginaInvalida = consulta.isError && traducirError(consulta.error).status === 404
  if (paginaInvalida && pagina > 1) setPagina(pagina - 1)

  const clientes = consulta.data?.results ?? []
  const hayFiltros = Boolean(busquedaDemorada || zona || lista || estado)
  const cerrar = () => setDialogo(null)

  return (
    <section className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Clientes</h1>
        {puedeEditar && (
          <Button onClick={() => setDialogo({ tipo: 'crear' })}>Nuevo cliente</Button>
        )}
      </div>

      <div
        role="search"
        className={`grid gap-3 ${puedeEditar ? 'sm:grid-cols-[1fr_auto_auto_auto]' : 'sm:grid-cols-[1fr_auto_auto]'}`}
      >
        <div>
          <label
            htmlFor="filtro-busqueda"
            className="mb-1 block text-sm font-medium text-slate-800"
          >
            Buscar
          </label>
          <input
            id="filtro-busqueda"
            type="search"
            placeholder="Nombre o CUIT"
            className={estiloControl}
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="filtro-zona" className="mb-1 block text-sm font-medium text-slate-800">
            Zona
          </label>
          <select
            id="filtro-zona"
            className={estiloControl}
            value={zona}
            onChange={(e) => setZona(e.target.value)}
          >
            <option value="">Todas</option>
            {(zonas.data ?? []).map((z) => (
              <option key={z.id} value={String(z.id)}>
                {z.activo ? z.nombre : `${z.nombre} (inactiva)`}
              </option>
            ))}
          </select>
        </div>
        {puedeEditar && (
          <div>
            <label htmlFor="filtro-lista" className="mb-1 block text-sm font-medium text-slate-800">
              Lista
            </label>
            <select
              id="filtro-lista"
              className={estiloControl}
              value={lista}
              onChange={(e) => setLista(e.target.value)}
            >
              <option value="">Todas</option>
              {(listas.data ?? []).map((l) => (
                <option key={l.id} value={String(l.id)}>
                  {l.activo ? l.nombre : `${l.nombre} (inactiva)`}
                </option>
              ))}
            </select>
          </div>
        )}
        <div>
          <label htmlFor="filtro-estado" className="mb-1 block text-sm font-medium text-slate-800">
            Estado
          </label>
          <select
            id="filtro-estado"
            className={estiloControl}
            value={estado}
            onChange={(e) => setEstado(e.target.value as FiltroEstado)}
          >
            <option value="">Todos</option>
            <option value="activos">Activos</option>
            <option value="inactivos">Inactivos</option>
          </select>
        </div>
      </div>

      {consulta.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando clientes…
        </p>
      ) : consulta.isError && !paginaInvalida ? (
        <div
          role="alert"
          className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
        >
          <p>{traducirError(consulta.error).mensaje}</p>
          <Button variante="secundario" className="mt-3" onClick={() => consulta.refetch()}>
            Reintentar
          </Button>
        </div>
      ) : clientes.length === 0 ? (
        <p className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
          {hayFiltros
            ? 'No hay clientes que coincidan con la búsqueda.'
            : 'Todavía no hay clientes cargados.'}
        </p>
      ) : (
        <>
          {/* Escritorio: tabla */}
          {/* La tabla se desplaza dentro de su caja si no entra (tablet): sin cortar columnas. */}
          <div
            role="region"
            aria-label="Tabla de clientes"
            tabIndex={0}
            className="relative hidden overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none md:block"
          >
            <table className="w-full text-left text-sm" aria-busy={consulta.isFetching}>
              <caption className="sr-only">Clientes</caption>
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  {['Comercio', 'CUIT', 'Localidad', 'Zona', 'Lista', 'Estado'].map((titulo) => (
                    <th key={titulo} scope="col" className="px-4 py-3 font-medium">
                      {titulo}
                    </th>
                  ))}
                  <th scope="col" className="px-4 py-3 font-medium">
                    <span className="sr-only">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {clientes.map((c) => (
                  <tr key={c.id}>
                    <td className="px-4 py-3">
                      <span className="block font-medium text-slate-900">{c.nombre_fantasia}</span>
                      <span className="block text-slate-500">{c.razon_social}</span>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-slate-700 tabular-nums">
                      {c.cuit}
                    </td>
                    <td className="px-4 py-3 text-slate-700">{c.localidad}</td>
                    <td className="px-4 py-3 text-slate-700">{c.zona.nombre}</td>
                    <td className="px-4 py-3 text-slate-700">{c.lista_precios.nombre}</td>
                    <td className="px-4 py-3">
                      <EtiquetaEstado activo={c.activo} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end">
                        <Acciones cliente={c} puedeEditar={puedeEditar} abrir={setDialogo} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Celular: tarjetas */}
          <ul className="space-y-3 md:hidden" aria-label="Clientes">
            {clientes.map((c) => (
              <li key={c.id} className="rounded-lg bg-white p-4 ring-1 ring-slate-200">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900">{c.nombre_fantasia}</p>
                    <p className="truncate text-sm text-slate-600">{c.razon_social}</p>
                  </div>
                  <EtiquetaEstado activo={c.activo} />
                </div>
                <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                  <dt className="text-slate-500">CUIT</dt>
                  <dd className="text-slate-800 tabular-nums">{c.cuit}</dd>
                  <dt className="text-slate-500">Localidad</dt>
                  <dd className="text-slate-800">{c.localidad}</dd>
                  <dt className="text-slate-500">Zona</dt>
                  <dd className="text-slate-800">{c.zona.nombre}</dd>
                  <dt className="text-slate-500">Lista</dt>
                  <dd className="text-slate-800">{c.lista_precios.nombre}</dd>
                </dl>
                <div className="mt-3">
                  <Acciones cliente={c} puedeEditar={puedeEditar} abrir={setDialogo} />
                </div>
              </li>
            ))}
          </ul>

          <Paginacion
            pagina={pagina}
            total={consulta.data?.count ?? 0}
            tamanioPagina={TAMANIO_PAGINA}
            hayAnterior={Boolean(consulta.data?.previous)}
            haySiguiente={Boolean(consulta.data?.next)}
            ocupado={consulta.isFetching}
            onCambiar={setPagina}
          />
        </>
      )}

      {dialogo?.tipo === 'ver' && <DetalleCliente cliente={dialogo.cliente} onCerrar={cerrar} />}
      {puedeEditar && dialogo?.tipo === 'crear' && <ModalCliente onCerrar={cerrar} />}
      {puedeEditar && dialogo?.tipo === 'editar' && (
        <ModalCliente cliente={dialogo.cliente} onCerrar={cerrar} />
      )}
      {puedeEditar && dialogo?.tipo === 'estado' && (
        <ConfirmarEstadoCliente cliente={dialogo.cliente} onCerrar={cerrar} />
      )}
    </section>
  )
}
