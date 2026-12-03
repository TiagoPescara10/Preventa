import { useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import type { Pedido, Perspectiva } from '../../types/pedido'
import { AccionesEstado } from './AccionesEstado'
import { DetallePedido } from './DetallePedido'
import { DialogoCancelarPedido } from './DialogoCancelarPedido'
import { tieneSiguientePaso } from './estados'
import { avisoDeBloqueo, describirCambio, type EstadoDetalle } from './modificacion'
import { usePedido } from './queries'

const volver =
  '-my-3 inline-flex items-center gap-1 py-3 text-sm font-medium text-slate-700 hover:text-slate-900 hover:underline'

const SEGUN_PERSPECTIVA = {
  cliente: {
    volver: { ruta: '/mis-pedidos', texto: 'Mis pedidos' },
    noEncontrado: 'Puede que el enlace esté mal o que el pedido no sea de tu comercio.',
  },
  distribuidora: {
    volver: { ruta: '/pedidos', texto: 'Pedidos' },
    noEncontrado: 'Puede que el enlace esté mal o que el pedido no exista.',
  },
} satisfies Record<Perspectiva, unknown>

type Textos = (typeof SEGUN_PERSPECTIVA)[Perspectiva]

/** 404: el pedido no existe o es de otro comercio (RN-12 no distingue entre los dos). */
function NoEncontrado({ textos }: { textos: Textos }) {
  return (
    <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
      <h1 className="text-xl font-semibold text-slate-900">No encontramos ese pedido</h1>
      <p className="mt-2 text-slate-600">{textos.noEncontrado}</p>
      <Link
        to={textos.volver.ruta}
        className="mt-4 inline-flex min-h-11 items-center rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700 sm:min-h-0"
      >
        Ir a {textos.volver.texto}
      </Link>
    </div>
  )
}

const enlacePrimario =
  'inline-flex min-h-11 sm:min-h-0 w-full items-center justify-center rounded-md bg-slate-900 px-4 py-2 ' +
  'text-sm ' +
  'font-medium text-white hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-slate-900 ' +
  'focus-visible:ring-offset-2 focus-visible:outline-none sm:w-auto'

/** Los cambios del editor que no se guardaron porque pasó el corte (409 de RN-03). */
function AvisoNoGuardado({ noGuardado }: { noGuardado: NonNullable<EstadoDetalle['noGuardado']> }) {
  return (
    <div
      role="alert"
      className="space-y-2 rounded-lg bg-amber-50 p-4 text-sm text-amber-900 ring-1 ring-amber-200"
    >
      <p className="font-semibold">No se guardaron los cambios.</p>
      <p>{noGuardado.mensaje}</p>
      {noGuardado.cambios.length > 0 && (
        <>
          <p>Lo que se quiso cambiar:</p>
          <ul className="list-disc pl-5">
            {noGuardado.cambios.map((c) => (
              <li key={c.producto}>{describirCambio(c)}</li>
            ))}
          </ul>
        </>
      )}
    </div>
  )
}

/** Modificar, cancelar y (para la distribuidora) avanzar el estado, según lo que se pueda. */
function Acciones({
  pedido,
  perspectiva,
  onCancelar,
}: {
  pedido: Pedido
  perspectiva: Perspectiva
  onCancelar: () => void
}) {
  const base = perspectiva === 'cliente' ? '/mis-pedidos' : '/pedidos'
  const conEstado = perspectiva === 'distribuidora' && tieneSiguientePaso(pedido.estado)
  if (!pedido.puede_modificar && !pedido.puede_cancelar && !conEstado) return null
  return (
    <>
      {pedido.puede_modificar && (
        <Link to={`${base}/${pedido.id}/modificar`} className={enlacePrimario}>
          Modificar pedido
        </Link>
      )}
      {pedido.puede_cancelar && (
        <Button variante="secundario" className="w-full sm:w-auto" onClick={onCancelar}>
          Cancelar pedido
        </Button>
      )}
      {conEstado && <AccionesEstado pedido={pedido} />}
    </>
  )
}

/**
 * Detalle de un pedido: el del CLIENTE en /mis-pedidos/:id (HU-10) y el de la
 * distribuidora en /pedidos/:id, con el comercio a la vista. Desde acá se modifica
 * (HU-12, en su propia pantalla) y se cancela (HU-12 y HU-14, con un diálogo).
 */
export function DetallePedidoPage({ perspectiva = 'cliente' }: { perspectiva?: Perspectiva }) {
  const textos = SEGUN_PERSPECTIVA[perspectiva]
  const { id } = useParams()
  const idValido = /^\d+$/.test(id ?? '') && Number(id) > 0
  const pedido = usePedido(Number(id), idValido)
  const error = pedido.isError ? traducirError(pedido.error) : null
  const { noGuardado } = (useLocation().state ?? {}) as EstadoDetalle
  // El diálogo vive acá: al cancelarse el pedido, el botón desaparece pero el diálogo no.
  const [cancelando, setCancelando] = useState(false)

  let contenido
  if (!idValido || error?.status === 404) {
    contenido = <NoEncontrado textos={textos} />
  } else if (error) {
    contenido = (
      <div
        role="alert"
        className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
      >
        <p>{error.mensaje}</p>
        <Button variante="secundario" className="mt-3" onClick={() => pedido.refetch()}>
          Reintentar
        </Button>
      </div>
    )
  } else if (!pedido.data) {
    contenido = (
      <p role="status" className="flex items-center gap-2 text-slate-600">
        <Spinner /> Cargando el pedido…
      </p>
    )
  } else {
    const acciones = (
      <Acciones
        pedido={pedido.data}
        perspectiva={perspectiva}
        onCancelar={() => setCancelando(true)}
      />
    )
    contenido = (
      <>
        {noGuardado && <AvisoNoGuardado noGuardado={noGuardado} />}
        <DetallePedido
          pedido={pedido.data}
          perspectiva={perspectiva}
          mostrarComercio={perspectiva === 'distribuidora'}
          aviso={avisoDeBloqueo(pedido.data, perspectiva)}
          acciones={
            pedido.data.puede_modificar ||
            pedido.data.puede_cancelar ||
            (perspectiva === 'distribuidora' && tieneSiguientePaso(pedido.data.estado))
              ? acciones
              : undefined
          }
        />
        {cancelando && (
          <DialogoCancelarPedido
            pedido={pedido.data}
            perspectiva={perspectiva}
            onCerrar={() => setCancelando(false)}
          />
        )}
      </>
    )
  }

  return (
    <section className="mx-auto max-w-3xl space-y-4 p-4 sm:p-6">
      <Link to={textos.volver.ruta} className={volver}>
        <span aria-hidden="true">←</span> {textos.volver.texto}
      </Link>
      {contenido}
    </section>
  )
}
