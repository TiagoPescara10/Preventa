import { useEffect, useState } from 'react'
import { flushSync } from 'react-dom'
import { Link, useSearchParams } from 'react-router'

import { Button } from '../../components/ui/Button'
import { Spinner } from '../../components/ui/Spinner'
import { traducirError } from '../../lib/errores'
import { formatearDiaCorto, formatearFechaHora } from '../../lib/format'
import type { HojaConsolidado } from '../../types/pedido'
import { conFiltro, fechaDeUrl, idDeUrl } from '../pedidos/filtrosUrl'
import { useConsolidado } from '../pedidos/queries'
import { useZonas } from '../zonas/queries'
import { agruparPorCategoria } from './consolidado'
import { FiltrosReparto } from './FiltrosReparto'

function plural(n: number, singular: string, plural: string) {
  return `${n.toLocaleString('es-AR')} ${n === 1 ? singular : plural}`
}

const celda = 'px-3 py-2 print:px-2 print:py-1.5'

/**
 * La hoja de una zona: tabla por categoría con código, producto, presentación, bultos y
 * una casilla vacía para tildar a mano al armar. Al imprimir, cada hoja empieza en una
 * página nueva (ver index.css).
 */
function Hoja({ hoja, dia }: { hoja: HojaConsolidado; dia: string }) {
  const idTitulo = `hoja-${hoja.zona.id}`
  const resumen = (
    <>
      Reparto del {dia} · {plural(hoja.cantidad_pedidos, 'pedido', 'pedidos')} ·{' '}
      <strong>{plural(hoja.total_bultos, 'bulto', 'bultos')}</strong>
    </>
  )
  return (
    <section aria-labelledby={idTitulo} className="hoja-consolidado space-y-3">
      {/* En papel, este encabezado va dentro del thead (abajo) para repetirse en cada página. */}
      <header className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b-2 border-slate-900 pb-2 print:hidden">
        <h2 id={idTitulo} className="text-xl font-semibold text-slate-900">
          {hoja.zona.nombre}
        </h2>
        <p className="text-sm text-slate-700">{resumen}</p>
      </header>
      <div
        role="region"
        aria-label={`Productos de ${hoja.zona.nombre}`}
        tabIndex={0}
        className="relative overflow-x-auto rounded-lg bg-white ring-1 ring-slate-200 focus-visible:ring-2 focus-visible:ring-slate-900 focus-visible:outline-none print:overflow-visible print:rounded-none print:ring-0"
      >
        <table className="w-full text-left text-sm text-slate-900 sm:min-w-[36rem] print:min-w-0 print:text-[11pt]">
          <caption className="sr-only">
            Productos a armar para {hoja.zona.nombre}, por categoría
          </caption>
          <thead className="bg-slate-50 text-slate-600 print:bg-transparent print:text-slate-900">
            {/* Solo en papel: zona y reparto arriba de cada página de la hoja. */}
            <tr aria-hidden="true" className="hidden print:table-row">
              <th colSpan={5} className="pb-2 text-left font-normal">
                <div className="flex items-baseline justify-between gap-4 border-b-2 border-slate-900 pb-2">
                  <span className="text-[16pt] font-semibold">{hoja.zona.nombre}</span>
                  <span className="text-[11pt]">{resumen}</span>
                </div>
              </th>
            </tr>
            <tr className="print:border-b print:border-slate-900">
              <th scope="col" className={`${celda} w-20 font-medium sm:w-28`}>
                Código
              </th>
              <th scope="col" className={`${celda} font-medium`}>
                Producto
              </th>
              {/* En el celular la presentación va debajo del producto. */}
              <th
                scope="col"
                className={`${celda} hidden font-medium sm:table-cell print:table-cell`}
              >
                Presentación
              </th>
              <th scope="col" className={`${celda} w-20 text-right font-medium`}>
                Bultos
              </th>
              <th scope="col" className={`${celda} w-16 text-center font-medium sm:w-20`}>
                Armado
              </th>
            </tr>
          </thead>
          {agruparPorCategoria(hoja.filas).map((grupo) => (
            <tbody
              key={grupo.categoria}
              className="divide-y divide-slate-200 print:divide-slate-400"
            >
              <tr className="fila-categoria bg-slate-100 print:bg-slate-200">
                <th scope="colgroup" colSpan={5} className={`${celda} font-semibold`}>
                  {grupo.categoria}{' '}
                  <span className="font-normal text-slate-600">
                    · {plural(grupo.bultos, 'bulto', 'bultos')}
                  </span>
                </th>
              </tr>
              {grupo.filas.map((fila) => (
                <tr key={fila.producto} aria-label={fila.nombre}>
                  <td className={`${celda} whitespace-nowrap text-slate-600 print:text-slate-900`}>
                    {fila.codigo}
                  </td>
                  <td className={`${celda} font-medium`}>
                    {fila.nombre}
                    <span className="block text-xs font-normal text-slate-600 sm:hidden print:hidden">
                      {fila.presentacion}
                    </span>
                  </td>
                  <td
                    className={`${celda} hidden text-slate-700 sm:table-cell print:table-cell print:text-slate-900`}
                  >
                    {fila.presentacion}
                  </td>
                  <td
                    className={`${celda} text-right text-base font-semibold tabular-nums print:text-[12pt]`}
                  >
                    {fila.bultos.toLocaleString('es-AR')}
                  </td>
                  <td className={`${celda} text-center`}>
                    {/* Para tildar a mano en el papel. */}
                    <span
                      aria-hidden="true"
                      className="inline-block size-5 rounded-sm border-2 border-slate-400 align-middle print:border-slate-900"
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>
    </section>
  )
}

/** Texto para `content` de CSS: sin comillas ni barras que lo corten. */
function textoCss(texto: string) {
  return texto.replace(/["\\]/g, '')
}

/**
 * Consolidado de armado (HU-16, RN-13) para ADMIN y OPERADOR, en
 * /panel/consolidado?fecha=&zona=: lo que hay que preparar para un reparto, una hoja por
 * zona con los productos agrupados por categoría (como se recorre el depósito).
 *
 * Está pensado para imprimir en A4 (index.css): sin menú, encabezado ni botones, cada
 * zona en una hoja nueva, filas que no se cortan entre páginas y, al pie de cada página,
 * la fecha de impresión y el número de página.
 */
export function ConsolidadoPage() {
  const [params, setParams] = useSearchParams()
  const fechaElegida = fechaDeUrl(params.get('fecha'))
  const zona = idDeUrl(params.get('zona'))
  const consulta = useConsolidado({ fecha: fechaElegida, zona })
  const zonas = useZonas({})
  const fecha = fechaElegida ?? consulta.data?.fecha
  const dia = fecha ? formatearDiaCorto(fecha) : null
  // Se actualiza al imprimir (con el botón o con Ctrl+P).
  const [impreso, setImpreso] = useState(() => new Date().toISOString())

  useEffect(() => {
    const alImprimir = () => flushSync(() => setImpreso(new Date().toISOString()))
    window.addEventListener('beforeprint', alImprimir)
    return () => window.removeEventListener('beforeprint', alImprimir)
  }, [])

  const hojas = consulta.data?.zonas ?? []
  const nombreZona = zona
    ? (hojas[0]?.zona.nombre ?? zonas.data?.find((z) => z.id === zona)?.nombre ?? '')
    : 'Todas las zonas'

  // El título de la pestaña es el nombre que el navegador propone para el PDF.
  useEffect(() => {
    if (!fecha) return
    const anterior = document.title
    document.title = `Consolidado ${fecha}${zona ? ` ${nombreZona}` : ''}`
    return () => {
      document.title = anterior
    }
  }, [fecha, zona, nombreZona])

  function filtrar(nombre: 'fecha' | 'zona', valor: string | number | undefined) {
    setParams(conFiltro(params, nombre, valor), { replace: true })
  }

  // Vuelve al panel con la misma fecha y zona de la URL (sin fecha, el panel también
  // muestra el próximo reparto).
  const volver = new URLSearchParams()
  if (fechaElegida) volver.set('fecha', fechaElegida)
  if (zona) volver.set('zona', String(zona))
  const rutaPanel = volver.size ? `/panel?${volver}` : '/panel'

  const vacio = consulta.data !== undefined && hojas.every((h) => h.filas.length === 0)

  let contenido
  if (consulta.isError && !consulta.data) {
    contenido = (
      <div
        role="alert"
        className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
      >
        <p>{traducirError(consulta.error).mensaje}</p>
        <Button variante="secundario" className="mt-3" onClick={() => consulta.refetch()}>
          Reintentar
        </Button>
      </div>
    )
  } else if (!consulta.data || !dia) {
    contenido = (
      <p role="status" className="flex items-center gap-2 text-slate-600">
        <Spinner /> Cargando el consolidado…
      </p>
    )
  } else if (vacio) {
    contenido = (
      <div className="rounded-lg bg-white p-6 text-center ring-1 ring-slate-200">
        <p className="font-medium text-slate-900">No hay pedidos para armar en esta fecha.</p>
        <p className="mt-1 text-sm text-slate-600">
          Entran los pedidos confirmados y en preparación
          {zona ? ` de ${nombreZona}` : ''} para el {dia}. Probá con otra fecha o zona.
        </p>
      </div>
    )
  } else {
    contenido = (
      <div className="space-y-8 print:space-y-0">
        {hojas
          .filter((h) => h.filas.length > 0)
          .map((hoja) => (
            <Hoja key={hoja.zona.id} hoja={hoja} dia={dia} />
          ))}
      </div>
    )
  }

  const pie = textoCss(
    `Consolidado de armado${dia ? ` · Reparto del ${dia}` : ''} · Impreso el ${formatearFechaHora(impreso)}`,
  )

  return (
    <section className="mx-auto max-w-5xl space-y-5 p-4 sm:p-6 print:max-w-none print:p-0">
      {/* Pie de cada página impresa (Chrome y Edge): fecha de impresión y número de página. */}
      <style>{`@media print { @page {
        @bottom-left { content: "${pie}"; font-size: 9pt; color: #334155; }
        @bottom-right { content: "Página " counter(page) " de " counter(pages); font-size: 9pt; color: #334155; }
      } }`}</style>

      <div className="space-y-4 print:hidden">
        <Link
          to={rutaPanel}
          className="-my-3 inline-flex items-center gap-1 py-3 text-sm font-medium text-slate-700 hover:text-slate-900 hover:underline"
        >
          <span aria-hidden="true">←</span> Volver al panel
        </Link>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-sm font-medium text-slate-500">Consolidado de armado</h1>
            <p aria-live="polite" className="text-2xl font-semibold text-slate-900 sm:text-3xl">
              {dia ? `Reparto del ${dia}` : 'Buscando el próximo reparto…'}
            </p>
            <p className="mt-1 text-slate-700">
              {nombreZona}
              {consulta.data && (
                <>
                  {' · '}
                  {plural(consulta.data.cantidad_pedidos, 'pedido', 'pedidos')} ·{' '}
                  <strong>{plural(consulta.data.total_bultos, 'bulto', 'bultos')}</strong>
                </>
              )}
            </p>
          </div>
          {consulta.data && !vacio && (
            <Button
              onClick={() => {
                flushSync(() => setImpreso(new Date().toISOString()))
                window.print()
              }}
            >
              Imprimir
            </Button>
          )}
        </div>
        <FiltrosReparto
          id="consolidado"
          fecha={fecha}
          fechaElegida={Boolean(fechaElegida)}
          zona={zona}
          onFecha={(valor) => filtrar('fecha', valor)}
          onZona={(valor) => filtrar('zona', valor)}
        />
      </div>

      {contenido}
    </section>
  )
}
