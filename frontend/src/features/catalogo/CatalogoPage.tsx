import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { Spinner } from '../../components/ui/Spinner'
import { useAuth } from '../../hooks/useAuth'
import { useDebounce } from '../../hooks/useDebounce'
import { traducirError } from '../../lib/errores'
import { BotonAgregar, type DestinoAgregar } from '../carrito/BotonAgregar'
import type { ListaDelCatalogo } from '../../types/catalogo'
import { useCatalogo, useCategoriasCatalogo, useListasCatalogo } from './queries'
import { TarjetaProducto } from './TarjetaProducto'

const chip =
  'shrink-0 min-h-11 sm:min-h-0 rounded-full px-3 py-1.5 text-sm font-medium whitespace-nowrap ring-1 ' +
  'focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none'

function ChipsCategorias({
  lista,
  esCliente,
  categoria,
  onCambiar,
}: {
  lista: number | undefined
  esCliente: boolean
  categoria: number | null
  onCambiar: (id: number | null) => void
}) {
  const categorias = useCategoriasCatalogo(lista, esCliente || lista !== undefined)
  const opciones = categorias.data ?? []
  if (opciones.length < 2) return null
  return (
    <div
      role="group"
      aria-label="Categorías"
      // En el celular los chips se deslizan de costado; en pantallas grandes, se acomodan.
      className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0"
    >
      {[{ id: null, nombre: 'Todas' }, ...opciones].map((c) => {
        const activa = categoria === c.id
        return (
          <button
            key={c.id ?? 'todas'}
            type="button"
            aria-pressed={activa}
            onClick={() => onCambiar(c.id)}
            className={`${chip} ${
              activa
                ? 'bg-slate-900 text-white ring-slate-900'
                : 'bg-white text-slate-700 ring-slate-300 hover:bg-slate-50'
            }`}
          >
            {c.nombre}
          </button>
        )
      })}
    </div>
  )
}

/** Pantalla completa para un 403 de RN-09 (comercio o lista inactivos). */
function SinAcceso({ mensaje }: { mensaje: string }) {
  return (
    <div
      role="alert"
      className="mx-auto max-w-md rounded-lg bg-white p-6 text-center ring-1 ring-amber-200"
    >
      <p className="text-lg font-semibold text-slate-900">No podés ver el catálogo</p>
      <p className="mt-2 text-slate-700">{mensaje}</p>
    </div>
  )
}

interface PropsProductos {
  lista: ListaDelCatalogo | undefined
  esCliente: boolean
  esAdmin: boolean
  /**
   * Muestra el botón "Agregar" sobre el carrito del contexto. Por defecto, solo para el
   * CLIENTE; la carga de un pedido a nombre de un cliente (HU-11) lo activa con su
   * propio carrito.
   */
  conCarrito?: boolean
  /** Textos del botón "Agregar": al carrito (por defecto) o al pedido que se modifica. */
  destino?: DestinoAgregar
}

/**
 * Búsqueda, filtros y la grilla de productos de una lista. Lo reusa la carga de un
 * pedido a nombre de un cliente (HU-11) con la lista de ese cliente.
 */
export function ProductosDelCatalogo({
  lista,
  esCliente,
  esAdmin,
  conCarrito = esCliente,
  destino,
}: PropsProductos) {
  const [busqueda, setBusqueda] = useState('')
  const [categoria, setCategoria] = useState<number | null>(null)
  const [conStock, setConStock] = useState(false)
  const busquedaDemorada = useDebounce(busqueda, 300).trim()

  const consulta = useCatalogo(
    {
      lista: lista?.id,
      search: busquedaDemorada || undefined,
      categoria: categoria ?? undefined,
      con_stock: conStock || undefined,
    },
    esCliente || lista !== undefined,
  )
  const productos = consulta.data?.pages.flatMap((p) => p.results) ?? []
  const total = consulta.data?.pages[0]?.count ?? 0
  const hayFiltros = Boolean(busquedaDemorada || categoria !== null || conStock)

  function limpiarFiltros() {
    setBusqueda('')
    setCategoria(null)
    setConStock(false)
  }

  if (consulta.isError && !consulta.data) {
    const error = traducirError(consulta.error)
    if (error.status === 403 && error.codigo) return <SinAcceso mensaje={error.mensaje} />
    return (
      <div
        role="alert"
        className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
      >
        <p>{error.mensaje}</p>
        <Button variante="secundario" className="mt-3" onClick={() => consulta.refetch()}>
          Reintentar
        </Button>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <div role="search" className="space-y-3">
        <div>
          <label htmlFor="catalogo-busqueda" className="sr-only">
            Buscar producto
          </label>
          <input
            id="catalogo-busqueda"
            type="search"
            placeholder="Buscar por nombre o código"
            className={estiloControl}
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
          />
        </div>
        <ChipsCategorias
          lista={lista?.id}
          esCliente={esCliente}
          categoria={categoria}
          onCambiar={setCategoria}
        />
        <label className="inline-flex min-h-11 items-center gap-2 text-sm text-slate-800 sm:min-h-0">
          <input
            type="checkbox"
            className="size-4 rounded border-slate-300"
            checked={conStock}
            onChange={(e) => setConStock(e.target.checked)}
          />
          Solo con stock
        </label>
      </div>

      {consulta.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando productos…
        </p>
      ) : productos.length === 0 ? (
        hayFiltros ? (
          <div className="rounded-md bg-white p-6 text-center ring-1 ring-slate-200">
            <p className="font-medium text-slate-900">No encontramos productos</p>
            <p className="mt-1 text-sm text-slate-600">
              {busquedaDemorada
                ? `Nada coincide con «${busquedaDemorada}» con los filtros elegidos.`
                : 'Ningún producto coincide con los filtros elegidos.'}
            </p>
            <Button variante="secundario" className="mt-3" onClick={limpiarFiltros}>
              Limpiar filtros
            </Button>
          </div>
        ) : (
          <div className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
            {esCliente ? (
              <p>
                Todavía no hay productos disponibles en tu lista de precios. Consultá con la
                distribuidora.
              </p>
            ) : (
              <>
                <p>La lista {lista?.nombre} todavía no tiene productos con precio.</p>
                {esAdmin && lista && (
                  <Link
                    to={`/listas-precios?lista=${lista.id}`}
                    className="mt-2 inline-block font-medium text-slate-900 underline"
                  >
                    Cargar precios en {lista.nombre}
                  </Link>
                )}
              </>
            )}
          </div>
        )
      ) : (
        <>
          <p aria-live="polite" className="text-sm text-slate-600">
            {total === 1 ? '1 producto' : `${total.toLocaleString('es-AR')} productos`}
          </p>
          <ul
            aria-label="Productos"
            aria-busy={consulta.isFetching}
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
          >
            {productos.map((item) => (
              <li key={item.id}>
                <TarjetaProducto
                  item={item}
                  acciones={conCarrito ? <BotonAgregar item={item} destino={destino} /> : undefined}
                />
              </li>
            ))}
          </ul>
          {consulta.hasNextPage && (
            <div className="flex flex-col items-center gap-2">
              <p className="text-sm text-slate-600">
                Mostrando {productos.length} de {total}
              </p>
              <Button
                variante="secundario"
                className="flex w-full items-center justify-center gap-2 sm:w-auto"
                onClick={() => consulta.fetchNextPage()}
                disabled={consulta.isFetchingNextPage}
              >
                {consulta.isFetchingNextPage && <Spinner />}
                Cargar más productos
              </Button>
              {consulta.isFetchNextPageError && (
                <p role="alert" className="text-sm text-red-700">
                  No se pudieron cargar más productos. Intentá de nuevo.
                </p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  )
}

/** Selector de lista para ADMIN y OPERADOR, guardado en la URL (?lista=). */
function useListaElegida(habilitada: boolean) {
  const [params, setParams] = useSearchParams()
  const listas = useListasCatalogo(habilitada)
  const opciones = listas.data ?? []
  const idEnUrl = Number(params.get('lista'))
  const elegida = opciones.find((l) => l.id === idEnUrl)
  // Sin lista válida en la URL, se elige la primera activa.
  const porDefecto = opciones.find((l) => l.activo) ?? opciones[0]

  useEffect(() => {
    if (habilitada && !elegida && porDefecto) {
      setParams({ lista: String(porDefecto.id) }, { replace: true })
    }
  }, [habilitada, elegida, porDefecto, setParams])

  return {
    listas,
    opciones,
    elegida,
    elegir: (id: number) => setParams({ lista: String(id) }),
  }
}

/**
 * Catálogo para armar pedidos, pensado primero para el celular (HU-08).
 * El CLIENTE ve los precios de la lista de su comercio; ADMIN y OPERADOR eligen la
 * lista arriba y además ven la cantidad en stock.
 */
export function CatalogoPage() {
  const { usuario } = useAuth()
  const esCliente = usuario?.rol === 'CLIENTE'
  const { listas, opciones, elegida, elegir } = useListaElegida(!esCliente)

  return (
    <section className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Catálogo</h1>
          {esCliente && usuario?.comercio && (
            <p className="text-slate-600">
              Precios para{' '}
              <strong className="font-medium">{usuario.comercio.nombre_fantasia}</strong>
            </p>
          )}
        </div>
        {!esCliente && opciones.length > 0 && (
          <div className="w-full sm:w-64">
            <label
              htmlFor="catalogo-lista"
              className="mb-1 block text-sm font-medium text-slate-800"
            >
              Lista de precios
            </label>
            <select
              id="catalogo-lista"
              className={estiloControl}
              value={elegida ? String(elegida.id) : ''}
              onChange={(e) => elegir(Number(e.target.value))}
            >
              {opciones.map((l) => (
                <option key={l.id} value={String(l.id)}>
                  {l.activo ? l.nombre : `${l.nombre} (inactiva)`}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {esCliente ? (
        <ProductosDelCatalogo lista={undefined} esCliente esAdmin={false} />
      ) : listas.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando listas…
        </p>
      ) : listas.isError ? (
        <div
          role="alert"
          className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
        >
          <p>{traducirError(listas.error).mensaje}</p>
          <Button variante="secundario" className="mt-3" onClick={() => listas.refetch()}>
            Reintentar
          </Button>
        </div>
      ) : opciones.length === 0 ? (
        <p className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
          Todavía no hay listas de precios.
          {usuario?.rol === 'ADMIN' && (
            <>
              {' '}
              <Link to="/listas-precios" className="font-medium text-slate-900 underline">
                Creá una en Listas de precios
              </Link>
              .
            </>
          )}
        </p>
      ) : (
        elegida && (
          // Al cambiar de lista, los filtros vuelven a cero (las categorías cambian).
          <ProductosDelCatalogo
            key={elegida.id}
            lista={elegida}
            esCliente={false}
            esAdmin={usuario?.rol === 'ADMIN'}
          />
        )
      )}
    </section>
  )
}
