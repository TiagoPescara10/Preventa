import { useEffect, useState } from 'react'
import { useBlocker } from 'react-router'

import { AlertaError } from '../../components/ui/AlertaError'
import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { EtiquetaEstado } from '../../components/ui/EtiquetaEstado'
import { Paginacion } from '../../components/ui/Paginacion'
import { Spinner } from '../../components/ui/Spinner'
import { useDebounce } from '../../hooks/useDebounce'
import { usePaginaSegunFiltros } from '../../hooks/usePaginaSegunFiltros'
import { traducirError } from '../../lib/errores'
import { erroresPorFila, precioParaInput, resumirCambios, textoCambios } from '../../lib/precios'
import type { PrecioDeLista } from '../../types/catalogo'
import { AvisoCambiosSinGuardar } from './AvisoCambiosSinGuardar'
import { useGuardarPrecios, useLista, usePreciosDeLista } from './queries'

const TAMANIO_PAGINA = 20

type Mostrar = '' | 'con' | 'sin'

const CON_PRECIO: Record<Mostrar, boolean | undefined> = { '': undefined, con: true, sin: false }

interface PropsInput {
  fila: PrecioDeLista
  valor: string
  error?: string
  modificado: boolean
  /** Prefijo de los ids (la fila se dibuja como tabla y como tarjeta). */
  prefijo: string
  onCambiar: (texto: string) => void
}

/** Input de precio de una fila. Vacío = el producto sale de la lista. */
function InputPrecio({ fila, valor, error, modificado, prefijo, onCambiar }: PropsInput) {
  const { producto } = fila
  const idError = `${prefijo}-precio-error-${producto.id}`
  const idAviso = `${prefijo}-precio-aviso-${producto.id}`
  const seQuita = modificado && !error && fila.precio !== null && !valor.trim()
  const descripcion = [error ? idError : null, seQuita ? idAviso : null].filter(Boolean).join(' ')
  return (
    <div>
      <div className="relative">
        <span
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 left-3 flex items-center text-slate-500"
        >
          $
        </span>
        <input
          type="text"
          inputMode="decimal"
          autoComplete="off"
          placeholder="Sin precio"
          aria-label={`Precio de ${producto.nombre}`}
          aria-invalid={error ? true : undefined}
          aria-describedby={descripcion || undefined}
          className={`${estiloControl} pl-7 text-right tabular-nums ${
            modificado && !error ? 'border-amber-500 bg-amber-50' : ''
          }`}
          value={valor}
          onChange={(e) => onCambiar(e.target.value)}
        />
      </div>
      {error && (
        <p id={idError} className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
      {seQuita && (
        <p id={idAviso} className="mt-1 text-sm text-amber-800">
          Se quita de la lista al guardar.
        </p>
      )}
    </div>
  )
}

function MarcaModificado() {
  return (
    <span className="ml-2 inline-flex rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-900">
      Modificado
    </span>
  )
}

/**
 * Precios de una lista: todos los productos con un input de precio. Los cambios se
 * acumulan y se guardan juntos (PATCH masivo, atómico). Antes de cambiar de página, de
 * filtro o de pantalla con cambios sin guardar, se pide confirmación.
 */
export function PreciosDeLista({ id, onVolver }: { id: number; onVolver: () => void }) {
  const lista = useLista(id)
  const guardar = useGuardarPrecios()

  const [busqueda, setBusqueda] = useState('')
  const [mostrar, setMostrar] = useState<Mostrar>('')
  const busquedaDemorada = useDebounce(busqueda, 300)
  const [pagina, setPagina] = usePaginaSegunFiltros(`${busquedaDemorada}|${mostrar}`)

  /** Lo escrito en cada input, por id de producto (solo los que se tocaron). */
  const [textos, setTextos] = useState<Record<number, string>>({})
  /** Errores del último 400, por id de producto. */
  const [erroresBackend, setErroresBackend] = useState<Record<number, string>>({})
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  /** Acción de la página (filtro, búsqueda, página) que espera confirmación. */
  const [pendiente, setPendiente] = useState<(() => void) | null>(null)

  const consulta = usePreciosDeLista(id, {
    search: busquedaDemorada || undefined,
    con_precio: CON_PRECIO[mostrar],
    page: pagina,
  })
  const paginaInvalida = consulta.isError && traducirError(consulta.error).status === 404
  if (paginaInvalida && pagina > 1) setPagina(pagina - 1)

  const filas = consulta.data?.results ?? []
  const resumen = resumirCambios(
    filas.map((f) => ({ productoId: f.producto.id, original: f.precio })),
    textos,
  )
  const cantidad = resumen.modificados.size
  const hayCambios = cantidad > 0
  const hayInvalidos = Object.keys(resumen.invalidos).length > 0

  // Navegar a otra pantalla (o volver al listado de listas) con cambios: pedir confirmación.
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      hayCambios &&
      (currentLocation.pathname !== nextLocation.pathname ||
        currentLocation.search !== nextLocation.search),
  )

  // Cerrar o recargar la pestaña con cambios: el aviso propio del navegador.
  useEffect(() => {
    if (!hayCambios) return
    const avisar = (evento: BeforeUnloadEvent) => evento.preventDefault()
    window.addEventListener('beforeunload', avisar)
    return () => window.removeEventListener('beforeunload', avisar)
  }, [hayCambios])

  function descartar() {
    setTextos({})
    setErroresBackend({})
    setErrorGeneral(null)
  }

  /** Corre `accion` directamente, o después de confirmar si hay cambios sin guardar. */
  function siNoHayCambios(accion: () => void) {
    if (hayCambios) setPendiente(() => accion)
    else accion()
  }

  function cambiarTexto(productoId: number, texto: string) {
    setTextos((t) => ({ ...t, [productoId]: texto }))
    setErroresBackend((errores) => {
      const resto = { ...errores }
      delete resto[productoId]
      return resto
    })
    setErrorGeneral(null)
  }

  function onGuardar() {
    if (hayInvalidos) {
      setErrorGeneral('Corregí los precios marcados antes de guardar.')
      return
    }
    const enviados = resumen.cambios
    setErrorGeneral(null)
    guardar.mutate(
      { id, cambios: enviados },
      {
        onSuccess: descartar,
        onError: (error) => {
          const porFila = erroresPorFila(error, enviados)
          if (porFila) {
            setErroresBackend(porFila)
            const n = Object.keys(porFila).length
            setErrorGeneral(
              `${n === 1 ? 'Hay 1 precio con error' : `Hay ${n} precios con error`}. No se guardó ningún cambio.`,
            )
          } else {
            setErrorGeneral(traducirError(error).mensaje)
          }
        },
      },
    )
  }

  function propsFila(fila: PrecioDeLista, prefijo: string): PropsInput {
    const productoId = fila.producto.id
    return {
      fila,
      prefijo,
      valor: textos[productoId] ?? precioParaInput(fila.precio),
      error: erroresBackend[productoId] ?? resumen.invalidos[productoId],
      modificado: resumen.modificados.has(productoId),
      onCambiar: (texto) => cambiarTexto(productoId, texto),
    }
  }

  const nombreLista = lista.data?.nombre ?? '…'

  return (
    <section className="space-y-4 p-4 pb-28 sm:p-6 sm:pb-28">
      <div>
        <Button variante="secundario" className="px-3 py-1.5" onClick={onVolver}>
          ← Listas de precios
        </Button>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Precios · {nombreLista}</h1>
        {lista.data && (
          <EtiquetaEstado activo={lista.data.activo} textos={['Activa', 'Inactiva']} />
        )}
      </div>
      <p className="text-sm text-slate-600">
        Escribí el precio en pesos: punto para los miles y coma para los centavos (por ejemplo
        38.500,50). Dejalo vacío para quitar el producto de la lista. Los cambios se guardan todos
        juntos.
      </p>

      <div role="search" className="grid gap-3 sm:grid-cols-[1fr_auto]">
        <div>
          <label
            htmlFor="filtro-busqueda"
            className="mb-1 block text-sm font-medium text-slate-800"
          >
            Buscar producto
          </label>
          <input
            id="filtro-busqueda"
            type="search"
            placeholder="Nombre o código"
            className={estiloControl}
            value={busqueda}
            onChange={(e) => {
              const valor = e.target.value
              siNoHayCambios(() => setBusqueda(valor))
            }}
          />
        </div>
        <div>
          <label htmlFor="filtro-mostrar" className="mb-1 block text-sm font-medium text-slate-800">
            Mostrar
          </label>
          <select
            id="filtro-mostrar"
            className={estiloControl}
            value={mostrar}
            onChange={(e) => {
              const valor = e.target.value as Mostrar
              siNoHayCambios(() => setMostrar(valor))
            }}
          >
            <option value="">Todos los productos</option>
            <option value="con">Con precio</option>
            <option value="sin">Sin precio</option>
          </select>
        </div>
      </div>

      {consulta.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando precios…
        </p>
      ) : consulta.isError && !paginaInvalida ? (
        <div
          role="alert"
          className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
        >
          <p>{traducirError(consulta.error).mensaje}</p>
          <Button variante="secundario" className="mt-3" onClick={() => consulta.refetch()}>
            Reintentar
          </Button>
        </div>
      ) : filas.length === 0 ? (
        <p className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
          {busquedaDemorada || mostrar
            ? 'No hay productos que coincidan con la búsqueda.'
            : 'Todavía no hay productos cargados. Crealos en Productos.'}
        </p>
      ) : (
        <>
          {/* Escritorio: tabla */}
          <div
            role="region"
            aria-label={`Tabla de precios de ${nombreLista}`}
            tabIndex={0}
            className="relative hidden overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none md:block"
          >
            <table className="w-full text-left text-sm" aria-busy={consulta.isFetching}>
              <caption className="sr-only">Precios de la lista {nombreLista}</caption>
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  {['Código', 'Producto', 'Categoría'].map((titulo) => (
                    <th key={titulo} scope="col" className="px-4 py-3 font-medium">
                      {titulo}
                    </th>
                  ))}
                  <th scope="col" className="w-56 px-4 py-3 font-medium">
                    Precio
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {filas.map((fila) => {
                  const p = propsFila(fila, 'tabla')
                  return (
                    <tr
                      key={fila.producto.id}
                      className={p.modificado ? 'bg-amber-50/60' : undefined}
                      data-modificado={p.modificado || undefined}
                    >
                      <td className="px-4 py-3 whitespace-nowrap text-slate-700">
                        {fila.producto.codigo}
                      </td>
                      <td className="px-4 py-3">
                        <span className="font-medium text-slate-900">{fila.producto.nombre}</span>
                        {p.modificado && <MarcaModificado />}
                        <span className="block text-slate-500">
                          {fila.producto.presentacion}
                          {!fila.producto.activo && ' · producto inactivo'}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-700">{fila.producto.categoria.nombre}</td>
                      <td className="px-4 py-3 align-top">
                        <InputPrecio {...p} />
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {/* Celular: tarjetas con el input */}
          <ul className="space-y-3 md:hidden" aria-label={`Precios de la lista ${nombreLista}`}>
            {filas.map((fila) => {
              const p = propsFila(fila, 'tarjeta')
              return (
                <li
                  key={fila.producto.id}
                  className={`rounded-lg p-4 ring-1 ${
                    p.modificado ? 'bg-amber-50 ring-amber-300' : 'bg-white ring-slate-200'
                  }`}
                  data-modificado={p.modificado || undefined}
                >
                  <p className="font-medium text-slate-900">
                    {fila.producto.nombre}
                    {p.modificado && <MarcaModificado />}
                  </p>
                  <p className="text-sm text-slate-600">
                    {fila.producto.presentacion} · {fila.producto.codigo} ·{' '}
                    {fila.producto.categoria.nombre}
                    {!fila.producto.activo && ' · producto inactivo'}
                  </p>
                  <div className="mt-3">
                    <InputPrecio {...p} />
                  </div>
                </li>
              )
            })}
          </ul>

          <Paginacion
            pagina={pagina}
            total={consulta.data?.count ?? 0}
            tamanioPagina={TAMANIO_PAGINA}
            hayAnterior={Boolean(consulta.data?.previous)}
            haySiguiente={Boolean(consulta.data?.next)}
            ocupado={consulta.isFetching}
            onCambiar={(nueva) => siNoHayCambios(() => setPagina(nueva))}
          />
        </>
      )}

      {/* Barra fija con el resumen de cambios y los botones. */}
      <div className="fixed inset-x-0 bottom-0 z-20 border-t border-slate-200 bg-white/95 px-4 py-3 shadow-[0_-4px_12px_rgba(0,0,0,0.05)] md:left-56">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p aria-live="polite" className="text-sm font-medium text-slate-700">
            {hayCambios ? textoCambios(cantidad) : 'Sin cambios'}
          </p>
          <div className="flex gap-2">
            <Button
              variante="secundario"
              onClick={descartar}
              disabled={!hayCambios || guardar.isPending}
            >
              Descartar
            </Button>
            <Button
              onClick={onGuardar}
              disabled={!hayCambios || guardar.isPending}
              className="flex items-center gap-2"
            >
              {guardar.isPending && <Spinner />}
              Guardar cambios
            </Button>
          </div>
        </div>
        <AlertaError mensaje={errorGeneral} className="mt-2" />
      </div>

      {(pendiente || blocker.state === 'blocked') && (
        <AvisoCambiosSinGuardar
          cantidad={cantidad}
          onDescartar={() => {
            descartar()
            if (blocker.state === 'blocked') blocker.proceed()
            pendiente?.()
            setPendiente(null)
          }}
          onSeguirEditando={() => {
            if (blocker.state === 'blocked') blocker.reset()
            setPendiente(null)
          }}
        />
      )}
    </section>
  )
}
