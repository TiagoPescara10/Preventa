import { Link, useParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import { DetallePedido } from './DetallePedido'
import { usePedido } from './queries'

const volver =
  'inline-flex items-center gap-1 text-sm font-medium text-slate-700 hover:text-slate-900 hover:underline'

/** 404: el pedido no existe o es de otro comercio (RN-12 no distingue entre los dos). */
function NoEncontrado() {
  return (
    <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
      <h1 className="text-xl font-semibold text-slate-900">No encontramos ese pedido</h1>
      <p className="mt-2 text-slate-600">
        Puede que el enlace esté mal o que el pedido no sea de tu comercio.
      </p>
      <Link
        to="/mis-pedidos"
        className="mt-4 inline-block rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-700"
      >
        Ir a Mis pedidos
      </Link>
    </div>
  )
}

/** Detalle de un pedido del CLIENTE (HU-10), en /mis-pedidos/:id. */
export function DetallePedidoPage() {
  const { id } = useParams()
  const idValido = /^\d+$/.test(id ?? '') && Number(id) > 0
  const pedido = usePedido(Number(id), idValido)
  const error = pedido.isError ? traducirError(pedido.error) : null

  let contenido
  if (!idValido || error?.status === 404) {
    contenido = <NoEncontrado />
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
    // Los botones de modificar y cancelar (HU-12) van en `acciones`.
    contenido = <DetallePedido pedido={pedido.data} />
  }

  return (
    <section className="mx-auto max-w-3xl space-y-4 p-4 sm:p-6">
      <Link to="/mis-pedidos" className={volver}>
        <span aria-hidden="true">←</span> Mis pedidos
      </Link>
      {contenido}
    </section>
  )
}
