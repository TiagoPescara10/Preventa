import { Link, useParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import type { Perspectiva } from '../../types/pedido'
import { AccionesEstado } from './AccionesEstado'
import { DetallePedido } from './DetallePedido'
import { tieneSiguientePaso } from './estados'
import { usePedido } from './queries'

const volver =
  'inline-flex items-center gap-1 text-sm font-medium text-slate-700 hover:text-slate-900 hover:underline'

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
        className="mt-4 inline-block rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700"
      >
        Ir a {textos.volver.texto}
      </Link>
    </div>
  )
}

/**
 * Detalle de un pedido: el del CLIENTE en /mis-pedidos/:id (HU-10) y el de la
 * distribuidora en /pedidos/:id, con el comercio a la vista.
 */
export function DetallePedidoPage({ perspectiva = 'cliente' }: { perspectiva?: Perspectiva }) {
  const textos = SEGUN_PERSPECTIVA[perspectiva]
  const { id } = useParams()
  const idValido = /^\d+$/.test(id ?? '') && Number(id) > 0
  const pedido = usePedido(Number(id), idValido)
  const error = pedido.isError ? traducirError(pedido.error) : null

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
    // La distribuidora avanza el estado desde acá (HU-13). Los botones de modificar y
    // cancelar (HU-12 y HU-14) también van en `acciones`.
    const conAcciones = perspectiva === 'distribuidora' && tieneSiguientePaso(pedido.data.estado)
    contenido = (
      <DetallePedido
        pedido={pedido.data}
        perspectiva={perspectiva}
        mostrarComercio={perspectiva === 'distribuidora'}
        acciones={conAcciones ? <AccionesEstado pedido={pedido.data} /> : undefined}
      />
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
