import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { EtiquetaEstado } from '../../components/ui/EtiquetaEstado'
import { Spinner } from '../../components/ui/Spinner'
import { abreviarDias, formatearHora, nombrarDias } from '../../lib/dias'
import { traducirError } from '../../lib/errores'
import { formatearMoneda } from '../../lib/format'
import type { Zona } from '../../types/zona'
import { ConfirmarEstadoZona } from './ConfirmarEstadoZona'
import { ModalZona } from './FormularioZona'
import { useZonas } from './queries'

type FiltroEstado = '' | 'activas' | 'inactivas'

type Dialogo =
  { tipo: 'crear' } | { tipo: 'editar'; zona: Zona } | { tipo: 'estado'; zona: Zona } | null

const TEXTOS_ESTADO = ['Activa', 'Inactiva'] as const

/** Días abreviados a la vista; el lector de pantalla lee los nombres completos. */
function Dias({ dias }: { dias: Zona['dias_reparto'] }) {
  return (
    <>
      <span aria-hidden="true">{abreviarDias(dias)}</span>
      <span className="sr-only">{nombrarDias(dias)}</span>
    </>
  )
}

function Acciones({
  zona,
  onEditar,
  onCambiarEstado,
}: {
  zona: Zona
  onEditar: () => void
  onCambiarEstado: () => void
}) {
  const accion = zona.activo ? 'Desactivar' : 'Activar'
  return (
    <div className="flex gap-2">
      <Button
        variante="secundario"
        className="px-3 py-1.5"
        aria-label={`Editar ${zona.nombre}`}
        onClick={onEditar}
      >
        Editar
      </Button>
      <Button
        variante="secundario"
        className="px-3 py-1.5"
        aria-label={`${accion} ${zona.nombre}`}
        onClick={onCambiarEstado}
      >
        {accion}
      </Button>
    </div>
  )
}

/** Zonas de reparto (solo ADMIN): listado con filtro por estado, alta, edición y activación. */
export function ZonasPage() {
  const [estado, setEstado] = useState<FiltroEstado>('')
  const [dialogo, setDialogo] = useState<Dialogo>(null)

  const consulta = useZonas({ activo: estado === '' ? undefined : estado === 'activas' })
  const zonas = consulta.data ?? []
  const cerrar = () => setDialogo(null)

  return (
    <section className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Zonas de reparto</h1>
        <Button onClick={() => setDialogo({ tipo: 'crear' })}>Nueva zona</Button>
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
          <Spinner /> Cargando zonas…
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
      ) : zonas.length === 0 ? (
        <p className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
          {estado ? 'No hay zonas con ese estado.' : 'Todavía no hay zonas. Creá la primera.'}
        </p>
      ) : (
        <>
          {/* Escritorio: tabla */}
          {/* La tabla se desplaza dentro de su caja si no entra (tablet): sin cortar columnas. */}
          <div
            role="region"
            aria-label="Tabla de zonas de reparto"
            tabIndex={0}
            className="relative hidden overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none md:block"
          >
            <table className="w-full text-left text-sm" aria-busy={consulta.isFetching}>
              <caption className="sr-only">Zonas de reparto</caption>
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Nombre
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Días de reparto
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Hora de corte
                  </th>
                  <th scope="col" className="px-4 py-3 text-right font-medium">
                    Monto mínimo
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
                {zonas.map((z) => (
                  <tr key={z.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{z.nombre}</td>
                    <td className="px-4 py-3 text-slate-700">
                      <Dias dias={z.dias_reparto} />
                    </td>
                    <td className="px-4 py-3 text-slate-700">{formatearHora(z.hora_corte)}</td>
                    <td className="px-4 py-3 text-right text-slate-700 tabular-nums">
                      {formatearMoneda(z.monto_minimo)}
                    </td>
                    <td className="px-4 py-3">
                      <EtiquetaEstado activo={z.activo} textos={TEXTOS_ESTADO} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end">
                        <Acciones
                          zona={z}
                          onEditar={() => setDialogo({ tipo: 'editar', zona: z })}
                          onCambiarEstado={() => setDialogo({ tipo: 'estado', zona: z })}
                        />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Celular: tarjetas */}
          <ul className="space-y-3 md:hidden" aria-label="Zonas de reparto">
            {zonas.map((z) => (
              <li key={z.id} className="rounded-lg bg-white p-4 ring-1 ring-slate-200">
                <div className="flex items-start justify-between gap-3">
                  <p className="font-medium text-slate-900">{z.nombre}</p>
                  <EtiquetaEstado activo={z.activo} textos={TEXTOS_ESTADO} />
                </div>
                <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                  <dt className="text-slate-500">Reparto</dt>
                  <dd className="text-slate-800">
                    <Dias dias={z.dias_reparto} />
                  </dd>
                  <dt className="text-slate-500">Corte</dt>
                  <dd className="text-slate-800">{formatearHora(z.hora_corte)}</dd>
                  <dt className="text-slate-500">Mínimo</dt>
                  <dd className="text-slate-800 tabular-nums">{formatearMoneda(z.monto_minimo)}</dd>
                </dl>
                <div className="mt-3">
                  <Acciones
                    zona={z}
                    onEditar={() => setDialogo({ tipo: 'editar', zona: z })}
                    onCambiarEstado={() => setDialogo({ tipo: 'estado', zona: z })}
                  />
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      {dialogo?.tipo === 'crear' && <ModalZona onCerrar={cerrar} />}
      {dialogo?.tipo === 'editar' && <ModalZona zona={dialogo.zona} onCerrar={cerrar} />}
      {dialogo?.tipo === 'estado' && <ConfirmarEstadoZona zona={dialogo.zona} onCerrar={cerrar} />}
    </section>
  )
}
