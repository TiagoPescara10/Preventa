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

/**
 * Alta y edición de zona, con las mismas reglas que el backend: nombre de hasta 100
 * caracteres, al menos un día de lunes a sábado (las casillas no permiten repetidos),
 * hora de corte y monto mínimo >= 0 con hasta 2 decimales (acepta coma o punto).
 */
export const zonaSchema = z.object({
  nombre: z
    .string()
    .trim()
    .min(1, 'Ingresá el nombre de la zona')
    .max(100, 'El nombre no puede superar los 100 caracteres'),
  dias_reparto: z.array(z.number().int().min(0).max(5)).min(1, 'Elegí al menos un día de reparto'),
  hora_corte: z.string().regex(/^([01]\d|2[0-3]):[0-5]\d$/, 'Ingresá la hora de corte'),
  monto_minimo: z
    .string()
    .trim()
    .min(1, 'Ingresá el monto mínimo')
    .refine((v) => !v.startsWith('-'), 'El monto mínimo no puede ser negativo')
    .refine(
      (v) => /^\d{1,10}([.,]\d{1,2})?$/.test(v),
      'Ingresá un monto válido, con hasta 2 decimales',
    ),
})

export type ZonaForm = z.infer<typeof zonaSchema>
