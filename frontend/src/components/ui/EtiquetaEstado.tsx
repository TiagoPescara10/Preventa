/** Etiqueta de estado de un registro con baja lógica (RN-09). */
export function EtiquetaEstado({
  activo,
  textos = ['Activo', 'Inactivo'],
}: {
  activo: boolean
  /** Texto para activo e inactivo, por ejemplo ['Activa', 'Inactiva'] para una zona. */
  textos?: readonly [string, string]
}) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
        activo ? 'bg-emerald-50 text-emerald-800' : 'bg-slate-100 text-slate-600'
      }`}
    >
      {activo ? textos[0] : textos[1]}
    </span>
  )
}
