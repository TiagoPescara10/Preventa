import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { EtiquetaEstado } from '../../components/ui/EtiquetaEstado'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import type { Categoria } from '../../types/catalogo'
import { ConfirmarEstadoCategoria } from './ConfirmarEstado'
import { ModalCategoria } from './FormularioCategoria'
import { useCategorias } from './queries'

type FiltroEstado = '' | 'activas' | 'inactivas'

type Dialogo =
  | { tipo: 'crear' }
  | { tipo: 'editar'; categoria: Categoria }
  | { tipo: 'estado'; categoria: Categoria }
  | null

const TEXTOS_ESTADO = ['Activa', 'Inactiva'] as const

function Acciones({
  categoria,
  abrir,
}: {
  categoria: Categoria
  abrir: (dialogo: Dialogo) => void
}) {
  const accion = categoria.activo ? 'Desactivar' : 'Activar'
  return (
    <div className="flex gap-2">
      <Button
        variante="secundario"
        className="px-3 py-1.5"
        aria-label={`Editar ${categoria.nombre}`}
        onClick={() => abrir({ tipo: 'editar', categoria })}
      >
        Editar
      </Button>
      <Button
        variante="secundario"
        className="px-3 py-1.5"
        aria-label={`${accion} ${categoria.nombre}`}
        onClick={() => abrir({ tipo: 'estado', categoria })}
      >
        {accion}
      </Button>
    </div>
  )
}

/** Categorías (solo ADMIN): listado con filtro por estado, alta, edición y activación. */
export function ListaCategorias() {
  const [estado, setEstado] = useState<FiltroEstado>('')
  const [dialogo, setDialogo] = useState<Dialogo>(null)

  const consulta = useCategorias({ activo: estado === '' ? undefined : estado === 'activas' })
  const categorias = consulta.data ?? []
  const cerrar = () => setDialogo(null)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div role="search" className="w-full sm:w-56">
          <label
            htmlFor="filtro-estado-categoria"
            className="mb-1 block text-sm font-medium text-slate-800"
          >
            Estado
          </label>
          <select
            id="filtro-estado-categoria"
            className={estiloControl}
            value={estado}
            onChange={(e) => setEstado(e.target.value as FiltroEstado)}
          >
            <option value="">Todas</option>
            <option value="activas">Activas</option>
            <option value="inactivas">Inactivas</option>
          </select>
        </div>
        <Button onClick={() => setDialogo({ tipo: 'crear' })}>Nueva categoría</Button>
      </div>

      {consulta.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando categorías…
        </p>
      ) : consulta.isError ? (
        <div
          role="alert"
          className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
        >
          <p>{traducirError(consulta.error).mensaje}</p>
          <Button variante="secundario" className="mt-3" onClick={() => consulta.refetch()}>
            Reintentar
          </Button>
        </div>
      ) : categorias.length === 0 ? (
        <p className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
          {estado
            ? 'No hay categorías con ese estado.'
            : 'Todavía no hay categorías. Creá la primera.'}
        </p>
      ) : (
        <>
          {/* Escritorio: tabla */}
          {/* La tabla se desplaza dentro de su caja si no entra (tablet): sin cortar columnas. */}
          <div
            role="region"
            aria-label="Tabla de categorías"
            tabIndex={0}
            className="relative hidden overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none md:block"
          >
            <table className="w-full text-left text-sm" aria-busy={consulta.isFetching}>
              <caption className="sr-only">Categorías</caption>
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Nombre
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
                {categorias.map((c) => (
                  <tr key={c.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{c.nombre}</td>
                    <td className="px-4 py-3">
                      <EtiquetaEstado activo={c.activo} textos={TEXTOS_ESTADO} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end">
                        <Acciones categoria={c} abrir={setDialogo} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Celular: tarjetas */}
          <ul className="space-y-3 md:hidden" aria-label="Categorías">
            {categorias.map((c) => (
              <li key={c.id} className="rounded-lg bg-white p-4 ring-1 ring-slate-200">
                <div className="flex items-start justify-between gap-3">
                  <p className="font-medium text-slate-900">{c.nombre}</p>
                  <EtiquetaEstado activo={c.activo} textos={TEXTOS_ESTADO} />
                </div>
                <div className="mt-3">
                  <Acciones categoria={c} abrir={setDialogo} />
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      {dialogo?.tipo === 'crear' && <ModalCategoria onCerrar={cerrar} />}
      {dialogo?.tipo === 'editar' && (
        <ModalCategoria categoria={dialogo.categoria} onCerrar={cerrar} />
      )}
      {dialogo?.tipo === 'estado' && (
        <ConfirmarEstadoCategoria categoria={dialogo.categoria} onCerrar={cerrar} />
      )}
    </div>
  )
}
