import { Link, useNavigate } from 'react-router'

import { estiloPrimario } from '../../components/ui/estilos'
import { useAuth } from '../../hooks/useAuth'
import { ArmadoPedido } from './ArmadoPedido'

function CarritoVacio() {
  return (
    <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
      <p className="font-medium text-slate-900">Tu carrito está vacío</p>
      <p className="mt-1 text-sm text-slate-600">
        Agregá productos desde el catálogo para armar tu pedido.
      </p>
      <Link
        to="/catalogo"
        className={`mt-3 inline-flex min-h-11 items-center rounded-md px-4 py-2 text-sm font-medium sm:min-h-0 ${estiloPrimario}`}
      >
        Ir al catálogo
      </Link>
    </div>
  )
}

/** Carrito del CLIENTE (HU-09): arma y confirma el pedido de su comercio. */
export function CarritoPage() {
  const { usuario } = useAuth()
  const navigate = useNavigate()
  const comercio = usuario?.comercio?.nombre_fantasia ?? ''

  return (
    <section className="mx-auto max-w-3xl space-y-4 p-4 sm:p-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-900">Tu pedido</h1>
        {comercio && (
          <p className="text-slate-600">
            Para <strong className="font-medium">{comercio}</strong>
          </p>
        )}
      </div>
      <ArmadoPedido
        comercio={comercio}
        perspectiva="cliente"
        rutaPedido={(id) => `/mis-pedidos/${id}`}
        onConfirmado={(pedido, estado) =>
          navigate(`/carrito/confirmado/${pedido.id}`, { state: estado })
        }
        vacio={<CarritoVacio />}
      />
    </section>
  )
}
