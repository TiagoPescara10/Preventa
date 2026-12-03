import { formatearMoneda } from '../../lib/format'
import type { Perspectiva } from '../../types/pedido'

const TEXTOS: Record<Perspectiva, { faltan: string; llegaste: string }> = {
  cliente: { faltan: 'Te faltan', llegaste: 'Llegaste al pedido mínimo de' },
  distribuidora: { faltan: 'Faltan', llegaste: 'Llega al pedido mínimo de' },
}

interface Props {
  /** Total estimado, en pesos. */
  total: number
  /** Mínimo de la zona (RN-01), decimal con punto. */
  minimo: string
  zona: string
  perspectiva: Perspectiva
}

/** Barra de pedido mínimo con el faltante (RN-01). Sin mínimo no ocupa lugar. */
export function BarraMinimo({ total, minimo: texto, zona, perspectiva }: Props) {
  const textos = TEXTOS[perspectiva]
  const minimo = Number(texto)
  if (minimo <= 0) return null
  const faltante = Math.max(0, minimo - total)
  const porcentaje = Math.min(100, Math.round((total / minimo) * 100))
  return (
    <div className="space-y-1">
      <div
        role="progressbar"
        aria-label="Pedido mínimo"
        aria-valuemin={0}
        aria-valuemax={minimo}
        aria-valuenow={Math.min(total, minimo)}
        aria-valuetext={`${formatearMoneda(Math.min(total, minimo))} de ${formatearMoneda(minimo)}`}
        className="h-2 overflow-hidden rounded-full bg-slate-200"
      >
        <div
          className={`h-full rounded-full ${faltante > 0 ? 'bg-amber-500' : 'bg-emerald-600'}`}
          style={{ width: `${porcentaje}%` }}
        />
      </div>
      <p className="text-sm text-slate-700">
        {faltante > 0 ? (
          <>
            {textos.faltan} <strong>{formatearMoneda(faltante)}</strong> para el pedido mínimo de{' '}
            {formatearMoneda(minimo)} de {zona}.
          </>
        ) : (
          <>
            {textos.llegaste} {formatearMoneda(minimo)}.
          </>
        )}
      </p>
    </div>
  )
}
