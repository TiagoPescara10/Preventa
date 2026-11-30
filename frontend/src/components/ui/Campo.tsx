import type { ReactNode } from 'react'

/** Props de accesibilidad que el control tiene que recibir para quedar asociado al label y al error. */
export interface PropsControl {
  id: string
  'aria-invalid': true | undefined
  'aria-describedby': string | undefined
}

interface Props {
  id: string
  label: string
  error?: string
  ayuda?: string
  children: (props: PropsControl) => ReactNode
}

/** Label real, control y mensaje de error debajo, conectados con aria-describedby. */
export function Campo({ id, label, error, ayuda, children }: Props) {
  const idError = `${id}-error`
  const idAyuda = `${id}-ayuda`
  const descripcion = [error ? idError : null, ayuda ? idAyuda : null].filter(Boolean).join(' ')

  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium text-slate-800">
        {label}
      </label>
      {children({
        id,
        'aria-invalid': error ? true : undefined,
        'aria-describedby': descripcion || undefined,
      })}
      {ayuda && (
        <p id={idAyuda} className="mt-1 text-sm text-slate-500">
          {ayuda}
        </p>
      )}
      {error && (
        <p id={idError} className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  )
}
