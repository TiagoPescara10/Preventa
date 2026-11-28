import { Spinner } from './Spinner'

/** Estado de carga de pantalla completa (por ejemplo, mientras se recupera la sesión). */
export function PantallaCarga({ mensaje = 'Cargando…' }: { mensaje?: string }) {
  return (
    <div role="status" className="flex min-h-dvh items-center justify-center gap-3 text-slate-600">
      <Spinner className="size-5" />
      <span>{mensaje}</span>
    </div>
  )
}
