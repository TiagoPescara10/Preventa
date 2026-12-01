import { Link } from 'react-router'

/**
 * Sección Pedidos de ADMIN y OPERADOR. Por ahora tiene el acceso a cargar un pedido a
 * nombre de un cliente (HU-11); el listado completo con filtros llega en el Sprint 5.
 */
export function PedidosPage() {
  return (
    <section className="mx-auto max-w-5xl space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Pedidos</h1>
        <Link
          to="/pedidos/nuevo"
          className="inline-flex w-full items-center justify-center rounded-md bg-slate-900 px-4 py-2.5 text-sm font-medium text-white hover:bg-slate-700 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:ring-offset-2 focus-visible:outline-none sm:w-auto"
        >
          <span aria-hidden="true" className="mr-1">
            +
          </span>
          Nuevo pedido
        </Link>
      </div>
      <p className="rounded-lg bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
        El listado de todos los pedidos va a estar disponible pronto. Mientras tanto, podés cargar
        un pedido a nombre de un cliente con «Nuevo pedido».
      </p>
    </section>
  )
}
