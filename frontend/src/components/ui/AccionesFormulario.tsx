import { Button } from './Button'
import { Spinner } from './Spinner'

/** Botones Cancelar y enviar de un formulario en modal. Mientras envía, los dos quedan deshabilitados. */
export function AccionesFormulario({
  enviando,
  onCancelar,
  texto,
}: {
  enviando: boolean
  onCancelar: () => void
  texto: string
}) {
  return (
    <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
      <Button variante="secundario" onClick={onCancelar} disabled={enviando}>
        Cancelar
      </Button>
      <Button type="submit" disabled={enviando} className="flex items-center justify-center gap-2">
        {enviando && <Spinner />}
        {enviando ? 'Guardando…' : texto}
      </Button>
    </div>
  )
}
