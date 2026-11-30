import { estiloControl } from './estilos'

interface Opcion {
  id: number
  nombre: string
}

interface Props {
  /** Props de accesibilidad de <Campo>. */
  props: object
  /** Valor controlado (id como texto) del formulario. */
  campo: { value: string; onChange: (valor: string) => void; onBlur: () => void }
  /** Opciones activas; undefined mientras cargan. */
  activas: readonly Opcion[] | undefined
  cargando: boolean
  conError: boolean
  /** La opción que ya tenía el registro al editarlo: se conserva aunque esté inactiva. */
  actual?: Opcion
  textos: { cargando: string; error: string; vacio: string; elegir: string }
}

/**
 * Select de una entidad con baja lógica (zona, categoría, lista de precios): solo ofrece
 * las activas (RN-09), más la actual marcada "(inactiva)" si se edita y ya no lo está.
 * Es controlado para que muestre la opción elegida aunque las opciones lleguen después.
 */
export function SelectActivas({
  props,
  campo,
  activas = [],
  cargando,
  conError,
  actual,
  textos,
}: Props) {
  const incluirActual = actual && !activas.some((o) => o.id === actual.id)
  return (
    <select
      className={estiloControl}
      {...props}
      value={campo.value}
      onChange={(e) => campo.onChange(e.target.value)}
      onBlur={campo.onBlur}
    >
      <option value="">
        {cargando
          ? textos.cargando
          : conError
            ? textos.error
            : activas.length === 0 && !incluirActual
              ? textos.vacio
              : textos.elegir}
      </option>
      {incluirActual && <option value={String(actual.id)}>{actual.nombre} (inactiva)</option>}
      {activas.map((o) => (
        <option key={o.id} value={String(o.id)}>
          {o.nombre}
        </option>
      ))}
    </select>
  )
}
