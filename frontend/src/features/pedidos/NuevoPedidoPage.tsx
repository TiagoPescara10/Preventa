import { type FormEvent, useEffect, useRef, useState } from 'react'
import { useBlocker, useNavigate } from 'react-router'

import { Button } from '../../components/ui/Button'
import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { Spinner } from '../../components/ui/Spinner'
import { useAuth } from '../../hooks/useAuth'
import { traducirError } from '../../lib/errores'
import { formatearMoneda } from '../../lib/format'
import type { Cliente } from '../../types/cliente'
import { ArmadoPedido } from '../carrito/ArmadoPedido'
import { CarritoEnMemoriaProvider } from '../carrito/CarritoEnMemoriaProvider'
import { useCarrito } from '../carrito/useCarrito'
import { ProductosDelCatalogo } from '../catalogo/CatalogoPage'
import { useCliente } from '../clientes/queries'
import { SelectorComercio } from '../clientes/SelectorComercio'

type Paso = 'cliente' | 'productos' | 'revisar'

const PASOS: { id: Paso; texto: string }[] = [
  { id: 'cliente', texto: 'Cliente' },
  { id: 'productos', texto: 'Productos' },
  { id: 'revisar', texto: 'Revisar y confirmar' },
]

function Pasos({ actual }: { actual: Paso }) {
  const indice = PASOS.findIndex((p) => p.id === actual)
  return (
    <ol aria-label="Pasos del pedido" className="flex gap-2 text-xs sm:text-sm">
      {PASOS.map((p, i) => (
        <li
          key={p.id}
          aria-current={i === indice ? 'step' : undefined}
          className={`flex-1 border-t-4 pt-1 ${
            i <= indice ? 'border-slate-900 text-slate-900' : 'border-slate-200 text-slate-500'
          } ${i === indice ? 'font-semibold' : ''}`}
        >
          {i + 1}. {p.texto}
        </li>
      ))}
    </ol>
  )
}

/** Paso 1: elegir el comercio (solo activos, RN-09). */
function ElegirCliente({ onElegir }: { onElegir: (id: number) => void }) {
  const [valor, setValor] = useState('')
  const [error, setError] = useState<string | undefined>()

  function continuar(e: FormEvent) {
    e.preventDefault()
    if (!valor) {
      setError('Elegí el cliente del pedido.')
      return
    }
    onElegir(Number(valor))
  }

  return (
    <form onSubmit={continuar} noValidate className="space-y-4">
      <SelectorComercio
        id="nuevo-pedido-cliente"
        valor={valor}
        onChange={(id) => {
          setValor(id)
          if (id) setError(undefined)
        }}
        onBlur={() => {}}
        error={error}
      />
      <Button type="submit" className="w-full sm:w-auto">
        Continuar
      </Button>
    </form>
  )
}

/** El cliente elegido, con su zona y su lista, y el botón para cambiarlo. */
function ClienteElegido({ cliente, onCambiar }: { cliente: Cliente; onCambiar: () => void }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3 rounded-lg bg-white p-4 ring-1 ring-slate-200">
      <div className="min-w-0">
        <p className="text-xs text-slate-500">Pedido para</p>
        <p className="text-lg font-semibold text-slate-900">{cliente.nombre_fantasia}</p>
        <p className="text-sm text-slate-600">
          {cliente.zona.nombre} · Lista {cliente.lista_precios.nombre}
        </p>
      </div>
      <Button variante="secundario" onClick={onCambiar}>
        Cambiar cliente
      </Button>
    </div>
  )
}

/** Resumen fijo abajo mientras se agregan productos: cuántos y el total estimado. */
function BarraIrARevisar({ onRevisar }: { onRevisar: () => void }) {
  const { cantidadProductos, totalEstimado } = useCarrito()
  if (cantidadProductos === 0) return null
  return (
    <div className="fixed inset-x-0 bottom-0 z-10 border-t border-slate-200 bg-white p-4 shadow-[0_-4px_12px_rgba(0,0,0,0.06)]">
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-3">
        <p>
          <span className="block text-sm text-slate-600">
            {cantidadProductos} {cantidadProductos === 1 ? 'producto' : 'productos'}
          </span>
          <span className="text-lg font-semibold text-slate-900 tabular-nums">
            {formatearMoneda(totalEstimado)}
          </span>
        </p>
        <Button className="py-3 text-base" onClick={onRevisar}>
          Revisar pedido
        </Button>
      </div>
    </div>
  )
}

function NuevoPedido() {
  const { usuario } = useAuth()
  const navigate = useNavigate()
  const { lineas, vaciar } = useCarrito()
  const [clienteId, setClienteId] = useState<number | null>(null)
  const [paso, setPaso] = useState<Paso>('cliente')
  const [preguntarCambio, setPreguntarCambio] = useState(false)
  const cliente = useCliente(clienteId)
  const hayProductos = lineas.length > 0
  // Al confirmar se vacía el carrito y se navega en el mismo momento: esto evita que el
  // aviso de salida lo frene.
  const confirmado = useRef(false)

  // Avisa antes de irse a otra pantalla con productos cargados (el carrito no se guarda).
  const salida = useBlocker(
    ({ currentLocation, nextLocation }) =>
      hayProductos && !confirmado.current && currentLocation.pathname !== nextLocation.pathname,
  )
  // Y antes de recargar o cerrar la pestaña.
  useEffect(() => {
    if (!hayProductos) return
    const avisar = (e: BeforeUnloadEvent) => e.preventDefault()
    window.addEventListener('beforeunload', avisar)
    return () => window.removeEventListener('beforeunload', avisar)
  }, [hayProductos])

  function elegir(id: number) {
    setClienteId(id)
    setPaso('productos')
  }

  function cambiarCliente() {
    vaciar()
    setClienteId(null)
    setPaso('cliente')
    setPreguntarCambio(false)
  }

  const nombre = cliente.data?.nombre_fantasia ?? ''

  let contenido
  if (paso === 'cliente' || clienteId === null) {
    contenido = <ElegirCliente onElegir={elegir} />
  } else if (cliente.isPending) {
    contenido = (
      <p role="status" className="flex items-center gap-2 text-slate-600">
        <Spinner /> Cargando el cliente…
      </p>
    )
  } else if (cliente.isError) {
    contenido = (
      <div
        role="alert"
        className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
      >
        <p>{traducirError(cliente.error).mensaje}</p>
        <div className="mt-3 flex gap-2">
          <Button variante="secundario" onClick={() => cliente.refetch()}>
            Reintentar
          </Button>
          <Button variante="secundario" onClick={cambiarCliente}>
            Elegir otro cliente
          </Button>
        </div>
      </div>
    )
  } else {
    const c = cliente.data
    contenido = (
      <div className="space-y-4">
        <ClienteElegido
          cliente={c}
          onCambiar={() => (hayProductos ? setPreguntarCambio(true) : cambiarCliente())}
        />
        {!c.activo && (
          <p
            role="alert"
            className="rounded-md bg-amber-50 p-3 text-sm text-amber-900 ring-1 ring-amber-200"
          >
            {c.nombre_fantasia} está inactivo: no se le pueden cargar pedidos.
          </p>
        )}
        {paso === 'productos' ? (
          <div className="pb-28">
            <ProductosDelCatalogo
              lista={{ id: c.lista_precios.id, nombre: c.lista_precios.nombre, activo: true }}
              esCliente={false}
              esAdmin={usuario?.rol === 'ADMIN'}
              conCarrito
            />
            <BarraIrARevisar onRevisar={() => setPaso('revisar')} />
          </div>
        ) : (
          <div className="space-y-4">
            <Button variante="secundario" onClick={() => setPaso('productos')}>
              <span aria-hidden="true">← </span>Seguir agregando productos
            </Button>
            <ArmadoPedido
              cliente={c.id}
              comercio={c.nombre_fantasia}
              perspectiva="distribuidora"
              rutaPedido={(id) => `/pedidos/${id}`}
              onConfirmado={(pedido, estado) => {
                confirmado.current = true
                navigate(`/pedidos/nuevo/confirmado/${pedido.id}`, { state: estado })
              }}
              vacio={
                <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
                  <p className="font-medium text-slate-900">El pedido todavía no tiene productos</p>
                  <Button className="mt-3" onClick={() => setPaso('productos')}>
                    Agregar productos
                  </Button>
                </div>
              }
            />
          </div>
        )}
      </div>
    )
  }

  return (
    <section className="mx-auto max-w-5xl space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold text-slate-900">Nuevo pedido</h1>
      <Pasos actual={clienteId === null ? 'cliente' : paso} />
      {contenido}

      {preguntarCambio && (
        <DialogoConfirmacion
          titulo="¿Cambiar de cliente?"
          textoConfirmar="Vaciar y cambiar"
          variante="peligro"
          pendiente={false}
          error={null}
          onConfirmar={cambiarCliente}
          onCerrar={() => setPreguntarCambio(false)}
        >
          El pedido tiene {lineas.length} {lineas.length === 1 ? 'producto' : 'productos'} para{' '}
          {nombre}. Si cambiás de cliente se vacía, porque los precios dependen de la lista de cada
          cliente.
        </DialogoConfirmacion>
      )}

      {salida.state === 'blocked' && (
        <DialogoConfirmacion
          titulo="¿Salir sin confirmar el pedido?"
          textoConfirmar="Salir y descartar"
          variante="peligro"
          pendiente={false}
          error={null}
          onConfirmar={() => salida.proceed()}
          onCerrar={() => salida.reset()}
        >
          El pedido para {nombre} tiene {lineas.length}{' '}
          {lineas.length === 1 ? 'producto' : 'productos'} y todavía no se confirmó. Si salís, se
          pierde.
        </DialogoConfirmacion>
      )}
    </section>
  )
}

/**
 * Carga de un pedido a nombre de un cliente (HU-11, ADMIN y OPERADOR), en tres pasos:
 * elegir el comercio, agregar productos del catálogo con la lista de ese comercio, y
 * revisar y confirmar con el mínimo, la fecha de entrega y el aviso de RN-04 de ese
 * comercio. Se aplican exactamente las mismas reglas que si pidiera el cliente.
 *
 * El carrito vive solo en esta pantalla (CarritoEnMemoriaProvider): no se guarda ni se
 * mezcla con otro. Es un pedido que se carga de una vez (por ejemplo, durante una
 * llamada); guardarlo dejaría carritos viejos de cada cliente con precios que pueden
 * haber cambiado y riesgo de cargar dos veces lo mismo, y en una PC compartida otro
 * operador lo vería. A cambio, se avisa antes de cambiar de cliente, de ir a otra
 * pantalla o de cerrar la pestaña si hay productos cargados.
 */
export function NuevoPedidoPage() {
  return (
    <CarritoEnMemoriaProvider>
      <NuevoPedido />
    </CarritoEnMemoriaProvider>
  )
}
