import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { textoCambios } from '../../lib/precios'

/** "Tenés N cambios sin guardar": descartarlos y seguir, o volver a editar. */
export function AvisoCambiosSinGuardar({
  cantidad,
  onDescartar,
  onSeguirEditando,
}: {
  cantidad: number
  onDescartar: () => void
  onSeguirEditando: () => void
}) {
  return (
    <DialogoConfirmacion
      titulo="Cambios sin guardar"
      textoConfirmar="Descartar cambios"
      variante="peligro"
      pendiente={false}
      error={null}
      onConfirmar={onDescartar}
      onCerrar={onSeguirEditando}
    >
      <p>
        Tenés {textoCambios(cantidad)} en esta página. Si seguís, se pierden. Para conservarlos,
        cancelá y tocá «Guardar cambios».
      </p>
    </DialogoConfirmacion>
  )
}
