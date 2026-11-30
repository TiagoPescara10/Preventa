import { z } from 'zod'

import { ROLES } from './roles'

/** Validación solo del lado del cliente; la fuente de verdad es el backend. */
export const loginSchema = z.object({
  email: z.email('Ingresá un email válido'),
  password: z.string().min(1, 'Ingresá tu contraseña'),
})

export type LoginForm = z.infer<typeof loginSchema>

const nombre = z
  .string()
  .trim()
  .min(1, 'Ingresá el nombre')
  .max(150, 'El nombre no puede superar los 150 caracteres')
const rol = z.enum(ROLES, { error: 'Elegí un rol' })

/** Alta de usuario. La fortaleza de la contraseña la valida el backend con más reglas. */
export const usuarioCrearSchema = z.object({
  email: z.email('Ingresá un email válido'),
  nombre,
  rol,
  password: z.string().min(8, 'La contraseña debe tener al menos 8 caracteres'),
})

export type UsuarioCrearForm = z.infer<typeof usuarioCrearSchema>

/** Edición: solo nombre y rol (el email no se edita). */
export const usuarioEditarSchema = z.object({ nombre, rol })

export type UsuarioEditarForm = z.infer<typeof usuarioEditarSchema>
