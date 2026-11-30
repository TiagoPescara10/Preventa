import { Button } from './Button'

interface Props {
  pagina: number
  total: number
  tamanioPagina: number
  hayAnterior: boolean
  haySiguiente: boolean
  /** true mientras se carga otra página: deshabilita los botones. */
  ocupado: boolean
  onCambiar: (pagina: number) => void
}

/** "1–20 de 45 · Página 1 de 3" con los botones Anterior y Siguiente. */
export function Paginacion({
  pagina,
  total,
  tamanioPagina,
  hayAnterior,
  haySiguiente,
  ocupado,
  onCambiar,
}: Props) {
  const totalPaginas = Math.max(1, Math.ceil(total / tamanioPagina))
  const desde = total === 0 ? 0 : (pagina - 1) * tamanioPagina + 1
  const hasta = Math.min(pagina * tamanioPagina, total)
  return (
    <nav
      aria-label="Paginación"
      className="flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600"
    >
      <p aria-live="polite">
        {desde}–{hasta} de {total} · Página {pagina} de {totalPaginas}
      </p>
      <div className="flex gap-2">
        <Button
          variante="secundario"
          onClick={() => onCambiar(pagina - 1)}
          disabled={!hayAnterior || ocupado}
        >
          Anterior
        </Button>
        <Button
          variante="secundario"
          onClick={() => onCambiar(pagina + 1)}
          disabled={!haySiguiente || ocupado}
        >
          Siguiente
        </Button>
      </div>
    </nav>
  )
}
