import { type ErrorTraducido } from '../../lib/errores'

/**
 * Mensaje para el usuario. A la RN-15 (un administrador no puede desactivarse ni
 * quitarse el rol ADMIN) le suma por qué existe la regla y cómo resolverlo.
 */
export function mensajeParaUsuario({ codigo, mensaje }: ErrorTraducido): string {
  if (codigo === 'RN-15') {
    return `${mensaje} Así evitamos que pierdas el acceso por error; otro administrador puede hacerlo.`
  }
  return mensaje
}
