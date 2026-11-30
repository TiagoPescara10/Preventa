/** Mensaje de error anunciado por lectores de pantalla (role="alert"). Sin mensaje no muestra nada. */
export function AlertaError({
  mensaje,
  className = '',
}: {
  mensaje: string | null
  className?: string
}) {
  if (!mensaje) return null
  return (
    <p
      role="alert"
      className={`rounded-md bg-red-50 px-3 py-2 text-sm text-red-800 ring-1 ring-red-200 ${className}`}
    >
      {mensaje}
    </p>
  )
}
