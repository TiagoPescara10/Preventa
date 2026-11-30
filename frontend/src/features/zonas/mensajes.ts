import { type ErrorTraducido } from '../../lib/errores'

/** Mensaje claro para la RN-09: no se puede desactivar una zona con clientes activos. */
export const MENSAJE_RN09 =
  'La zona tiene clientes activos y no se puede desactivar. Pasá esos clientes a otra zona o desactivalos, y volvé a intentar.'

/** Mensaje para el usuario. La RN-09 se explica con qué hacer para resolverla. */
export function mensajeParaZona({ codigo, mensaje }: ErrorTraducido): string {
  if (codigo === 'RN-09') return MENSAJE_RN09
  return mensaje
}
