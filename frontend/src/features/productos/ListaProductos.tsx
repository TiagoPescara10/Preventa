import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { EtiquetaEstado } from '../../components/ui/EtiquetaEstado'
import { Paginacion } from '../../components/ui/Paginacion'
import { Spinner } from '../../components/ui/Spinner'
import { useDebounce } from '../../hooks/useDebounce'
import { usePaginaSegunFiltros } from '../../hooks/usePaginaSegunFiltros'
import { traducirError } from '../../lib/errores'
import type { Producto } from '../../types/catalogo'
import { ConfirmarEstadoProducto } from './ConfirmarEstado'
import { EstadoStock } from './EstadoStock'
import { ModalProducto } from './FormularioProducto'
import { ModalStock } from './ModalStock'
import { useCategorias, useProductos } from './queries'

const TAMANIO_PAGINA = 20

type FiltroEstado = '' | 'activos' | 'inactivos'

type Dialogo =
  | { tipo: 'crear' }
  | { tipo: 'editar'; producto: Producto }
  | { tipo: 'stock'; producto: Producto }
  | { tipo: 'estado'; producto: Producto }
  | null

function Acciones({
  producto,
  puedeEditar,
  abrir,
}: {
  producto: Producto
  puedeEditar: boolean
  abrir: (dialogo: Dialogo) => void
}) {
  // El aria-label empieza con el texto visible y suma a qué producto afecta.
  const accion = producto.activo ? 'Desactivar' : 'Activar'
  const nombre = producto.nombre
  const boton = 'px-3 py-1.5 whitespace-nowrap'
  return (
    <div className="flex flex-wrap gap-2 md:flex-nowrap">
      <Button
        variante="secundario"
        className={boton}
        aria-label={`Actualizar stock de ${nombre}`}
        onClick={() => abrir({ tipo: 'stock', producto })}
      >
        Actualizar stock
      </Button>
      {puedeEditar && (
        <>
          <Button
            variante="secundario"
            className={boton}
            aria-label={`Editar ${nombre}`}
            onClick={() => abrir({ tipo: 'editar', producto })}
          >
            Editar
          </Button>
          <Button
            variante="secundario"
            className={boton}
            aria-label={`${accion} ${nombre}`}
            onClick={() => abrir({ tipo: 'estado', producto })}
          >
            {accion}
          </Button>
        </>
      )}
    </div>
  )
}

/**
 * Productos. ADMIN: listado, alta, edición, activación y stock. OPERADOR: el mismo
 * listado y "Actualizar stock", sin ABM (el backend también le da 403).
 */
export function ListaProductos({ puedeEditar }: { puedeEditar: boolean }) {
  const [busqueda, setBusqueda] = useState('')
  const [categoria, setCategoria] = useState('')
  const [estado, setEstado] = useState<FiltroEstado>('')
  const [dialogo, setDialogo] = useState<Dialogo>(null)

  const busquedaDemorada = useDebounce(busqueda, 300)
  const [pagina, setPagina] = usePaginaSegunFiltros(`${busquedaDemorada}|${categoria}|${estado}`)
  const categorias = useCategorias({})

  const consulta = useProductos({
    search: busquedaDemorada || undefined,
    categoria: categoria ? Number(categoria) : undefined,
    activo: estado === '' ? undefined : estado === 'activos',
    page: pagina,
  })

  // Si la página quedó vacía (por ejemplo, al desactivar el último de la página con el
  // filtro "Activos"), el backend responde 404: se vuelve a la página anterior.
  const paginaInvalida = consulta.isError && traducirError(consulta.error).status === 404
  if (paginaInvalida && pagina > 1) setPagina(pagina - 1)

  const productos = consulta.data?.results ?? []
  const hayFiltros = Boolean(busquedaDemorada || categoria || estado)
  const cerrar = () => setDialogo(null)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <div
          role="search"
          className="grid w-full gap-3 sm:w-auto sm:flex-1 sm:grid-cols-[1fr_auto_auto]"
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
              placeholder="Nombre o código"
              className={estiloControl}
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
            />
          </div>
          <div>
            <label
              htmlFor="filtro-categoria"
              className="mb-1 block text-sm font-medium text-slate-800"
            >
              Categoría
            </label>
            <select
              id="filtro-categoria"
              className={estiloControl}
              value={categoria}
              onChange={(e) => setCategoria(e.target.value)}
            >
              <option value="">Todas</option>
              {(categorias.data ?? []).map((c) => (
                <option key={c.id} value={String(c.id)}>
                  {c.activo ? c.nombre : `${c.nombre} (inactiva)`}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label
              htmlFor="filtro-estado"
              className="mb-1 block text-sm font-medium text-slate-800"
            >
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
        {puedeEditar && (
          <Button onClick={() => setDialogo({ tipo: 'crear' })}>Nuevo producto</Button>
        )}
      </div>

      {consulta.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando productos…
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
      ) : productos.length === 0 ? (
        <p className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
          {hayFiltros
            ? 'No hay productos que coincidan con la búsqueda.'
            : 'Todavía no hay productos cargados.'}
        </p>
      ) : (
        <>
          {/* Escritorio: tabla */}
          {/* La tabla se desplaza dentro de su caja si no entra (tablet): sin cortar columnas. */}
          <div
            role="region"
            aria-label="Tabla de productos"
            tabIndex={0}
            className="relative hidden overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none md:block"
          >
            <table className="w-full text-left text-sm" aria-busy={consulta.isFetching}>
              <caption className="sr-only">Productos</caption>
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  {['Código', 'Nombre', 'Presentación', 'Categoría'].map((titulo) => (
                    <th key={titulo} scope="col" className="px-4 py-3 font-medium">
                      {titulo}
                    </th>
                  ))}
                  <th scope="col" className="px-4 py-3 text-right font-medium">
                    Stock
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Estado
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    <span className="sr-only">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {productos.map((p) => (
                  <tr key={p.id}>
                    <td className="px-4 py-3 whitespace-nowrap text-slate-700">{p.codigo}</td>
                    <td className="px-4 py-3 font-medium text-slate-900">{p.nombre}</td>
                    <td className="px-4 py-3 text-slate-700">{p.presentacion}</td>
                    <td className="px-4 py-3 text-slate-700">{p.categoria.nombre}</td>
                    <td className="px-4 py-3 text-right text-slate-700">
                      <EstadoStock stock={p.stock_disponible} />
                    </td>
                    <td className="px-4 py-3">
                      <EtiquetaEstado activo={p.activo} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end">
                        <Acciones producto={p} puedeEditar={puedeEditar} abrir={setDialogo} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Celular: tarjetas */}
          <ul className="space-y-3 md:hidden" aria-label="Productos">
            {productos.map((p) => (
              <li key={p.id} className="rounded-lg bg-white p-4 ring-1 ring-slate-200">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900">{p.nombre}</p>
                    <p className="text-sm text-slate-600">{p.presentacion}</p>
                  </div>
                  <EtiquetaEstado activo={p.activo} />
                </div>
                <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                  <dt className="text-slate-500">Código</dt>
                  <dd className="text-slate-800">{p.codigo}</dd>
                  <dt className="text-slate-500">Categoría</dt>
                  <dd className="text-slate-800">{p.categoria.nombre}</dd>
                  <dt className="text-slate-500">Stock</dt>
                  <dd className="text-slate-800">
                    <EstadoStock stock={p.stock_disponible} />
                  </dd>
                </dl>
                <div className="mt-3">
                  <Acciones producto={p} puedeEditar={puedeEditar} abrir={setDialogo} />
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

      {dialogo?.tipo === 'stock' && <ModalStock producto={dialogo.producto} onCerrar={cerrar} />}
      {puedeEditar && dialogo?.tipo === 'crear' && <ModalProducto onCerrar={cerrar} />}
      {puedeEditar && dialogo?.tipo === 'editar' && (
        <ModalProducto producto={dialogo.producto} onCerrar={cerrar} />
      )}
      {puedeEditar && dialogo?.tipo === 'estado' && (
        <ConfirmarEstadoProducto producto={dialogo.producto} onCerrar={cerrar} />
      )}
    </div>
  )
}
