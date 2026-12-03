import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { fechaDeUrl, idDeUrl } from '../pedidos/filtrosUrl'
import { useZonas } from '../zonas/queries'

interface Props {
  /** Prefijo de los ids de los controles (dos pantallas no comparten ids). */
  id: string
  /** La fecha a la vista: la elegida o, sin elegir, la del backend. */
  fecha: string | undefined
  /** true si la fecha viene de la URL: ofrece volver al próximo reparto. */
  fechaElegida: boolean
  zona: number | undefined
  onFecha: (fecha: string | undefined) => void
  onZona: (zona: number | undefined) => void
}

/** Fecha de entrega y zona de un reparto: los usan el panel (HU-15) y el consolidado (HU-16). */
export function FiltrosReparto({ id, fecha, fechaElegida, zona, onFecha, onZona }: Props) {
  const zonas = useZonas({})
  return (
    <div
      role="search"
      className="grid gap-3 sm:grid-cols-[auto_1fr_auto] sm:items-end print:hidden"
    >
      <div>
        <label htmlFor={`${id}-fecha`} className="mb-1 block text-sm font-medium text-slate-800">
          Fecha de entrega
        </label>
        <input
          id={`${id}-fecha`}
          type="date"
          className={estiloControl}
          value={fecha ?? ''}
          onChange={(e) => onFecha(fechaDeUrl(e.target.value))}
        />
      </div>
      <div>
        <label htmlFor={`${id}-zona`} className="mb-1 block text-sm font-medium text-slate-800">
          Zona
        </label>
        <select
          id={`${id}-zona`}
          className={estiloControl}
          value={zona ? String(zona) : ''}
          onChange={(e) => onZona(idDeUrl(e.target.value))}
        >
          <option value="">Todas</option>
          {(zonas.data ?? []).map((z) => (
            <option key={z.id} value={String(z.id)}>
              {z.activo ? z.nombre : `${z.nombre} (inactiva)`}
            </option>
          ))}
        </select>
      </div>
      {fechaElegida && (
        <Button variante="secundario" onClick={() => onFecha(undefined)}>
          Ir al próximo reparto
        </Button>
      )}
    </div>
  )
}
