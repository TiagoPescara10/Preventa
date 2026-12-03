import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { EtiquetaEstado } from '../../components/ui/EtiquetaEstado'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import type { ListaPrecios } from '../../types/catalogo'
import { ConfirmarEstadoLista } from './ConfirmarEstadoLista'
import { ModalLista } from './FormularioLista'
import { useListasPrecios } from './queries'

type FiltroEstado = '' | 'activas' | 'inactivas'

type Dialogo =
  | { tipo: 'crear' }
  | { tipo: 'editar'; lista: ListaPrecios }
  | { tipo: 'estado'; lista: ListaPrecios }
  | null

const TEXTOS_ESTADO = ['Activa', 'Inactiva'] as const

function Acciones({
  lista,
  onVerPrecios,
  abrir,
}: {
  lista: ListaPrecios
  onVerPrecios: (id: number) => void
  abrir: (dialogo: Dialogo) => void
}) {
  const accion = lista.activo ? 'Desactivar' : 'Activar'
  const boton = 'px-3 py-1.5 whitespace-nowrap'
  return (
    <div className="flex flex-wrap gap-2 md:flex-nowrap">
      <Button
        className={boton}
        aria-label={`Precios de ${lista.nombre}`}
        onClick={() => onVerPrecios(lista.id)}
      >
        Precios
      </Button>
      <Button
        variante="secundario"
        className={boton}
        aria-label={`Editar ${lista.nombre}`}
        onClick={() => abrir({ tipo: 'editar', lista })}
      >
        Editar
      </Button>
      <Button
        variante="secundario"
        className={boton}
        aria-label={`${accion} ${lista.nombre}`}
        onClick={() => abrir({ tipo: 'estado', lista })}
      >
        {accion}
      </Button>
    </div>
  )
}

/** Listas de precios: listado con filtro por estado, alta, edición y activación. */
export function ListadoListas({ onVerPrecios }: { onVerPrecios: (id: number) => void }) {
  const [estado, setEstado] = useState<FiltroEstado>('')
  const [dialogo, setDialogo] = useState<Dialogo>(null)

  const consulta = useListasPrecios({ activo: estado === '' ? undefined : estado === 'activas' })
  const listas = consulta.data ?? []
  const cerrar = () => setDialogo(null)

  return (
    <section className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Listas de precios</h1>
        <Button onClick={() => setDialogo({ tipo: 'crear' })}>Nueva lista</Button>
      </div>

      <div role="search" className="sm:w-56">
        <label htmlFor="filtro-estado" className="mb-1 block text-sm font-medium text-slate-800">
          Estado
        </label>
        <select
          id="filtro-estado"
          className={estiloControl}
          value={estado}
          onChange={(e) => setEstado(e.target.value as FiltroEstado)}
        >
          <option value="">Todas</option>
          <option value="activas">Activas</option>
          <option value="inactivas">Inactivas</option>
        </select>
      </div>

      {consulta.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando listas…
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
      ) : listas.length === 0 ? (
        <p className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
          {estado ? 'No hay listas con ese estado.' : 'Todavía no hay listas. Creá la primera.'}
        </p>
      ) : (
        <>
          {/* Escritorio: tabla */}
          {/* La tabla se desplaza dentro de su caja si no entra (tablet): sin cortar columnas. */}
          <div
            role="region"
            aria-label="Tabla de listas de precios"
            tabIndex={0}
            className="relative hidden overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none md:block"
          >
            <table className="w-full text-left text-sm" aria-busy={consulta.isFetching}>
              <caption className="sr-only">Listas de precios</caption>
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
                {listas.map((l) => (
                  <tr key={l.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{l.nombre}</td>
                    <td className="px-4 py-3">
                      <EtiquetaEstado activo={l.activo} textos={TEXTOS_ESTADO} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end">
                        <Acciones lista={l} onVerPrecios={onVerPrecios} abrir={setDialogo} />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Celular: tarjetas */}
          <ul className="space-y-3 md:hidden" aria-label="Listas de precios">
            {listas.map((l) => (
              <li key={l.id} className="rounded-lg bg-white p-4 ring-1 ring-slate-200">
                <div className="flex items-start justify-between gap-3">
                  <p className="font-medium text-slate-900">{l.nombre}</p>
                  <EtiquetaEstado activo={l.activo} textos={TEXTOS_ESTADO} />
                </div>
                <div className="mt-3">
                  <Acciones lista={l} onVerPrecios={onVerPrecios} abrir={setDialogo} />
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      {dialogo?.tipo === 'crear' && <ModalLista onCerrar={cerrar} />}
      {dialogo?.tipo === 'editar' && <ModalLista lista={dialogo.lista} onCerrar={cerrar} />}
      {dialogo?.tipo === 'estado' && (
        <ConfirmarEstadoLista lista={dialogo.lista} onCerrar={cerrar} />
      )}
    </section>
  )
}
