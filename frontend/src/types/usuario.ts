export type Rol = 'ADMIN' | 'OPERADOR' | 'CLIENTE'

export interface Usuario {
  id: number
  email: string
  nombre: string
  rol: Rol
}

/** Usuario tal como lo devuelven los endpoints de gestión (/usuarios/). */
export interface UsuarioAdmin extends Usuario {
  activo: boolean
  creado_en: string
  actualizado_en: string
}
