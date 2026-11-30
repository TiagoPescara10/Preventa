import type { Rol } from '../types/usuario'

/** Todos los roles, en el orden en que se muestran en filtros y formularios. */
export const ROLES = ['ADMIN', 'OPERADOR', 'CLIENTE'] as const satisfies readonly Rol[]

/** Nombre de cada rol para mostrar al usuario. */
export const ETIQUETA_ROL: Record<Rol, string> = {
  ADMIN: 'Administrador',
  OPERADOR: 'Operador',
  CLIENTE: 'Cliente',
}
