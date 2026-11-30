import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'

import { type ErrorTraducido, MENSAJES, traducirError } from './errores'

/**
 * Pasa los errores por campo de un 400 a React Hook Form (debajo de cada input) y
 * devuelve el mensaje general para mostrar debajo del formulario, o null si no hace falta.
 *
 * - Errores de campos que el formulario no tiene: van al mensaje general.
 * - Reglas de negocio, 409, errores de red...: el mensaje general pasa por `mensaje`,
 *   que cada pantalla puede usar para explicar mejor sus reglas.
 */
export function aplicarErrorDelBackend<T extends FieldValues>(
  error: unknown,
  campos: readonly Path<T>[],
  setError: UseFormSetError<T>,
  mensaje: (traducido: ErrorTraducido) => string = (t) => t.mensaje,
): string | null {
  const traducido = traducirError(error)
  const otrosErrores: string[] = []
  for (const [campo, mensajes] of Object.entries(traducido.campos ?? {})) {
    if ((campos as readonly string[]).includes(campo)) {
      setError(campo as Path<T>, { message: mensajes.join(' ') })
    } else {
      otrosErrores.push(...mensajes)
    }
  }
  if (otrosErrores.length) return otrosErrores.join(' ')
  // Si todos los errores quedaron debajo de su campo, no hace falta un mensaje general.
  if (traducido.campos && traducido.mensaje === MENSAJES.datosInvalidos) return null
  return mensaje(traducido)
}
