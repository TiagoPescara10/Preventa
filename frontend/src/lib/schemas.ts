import { z } from 'zod'

/** Validación solo del lado del cliente; la fuente de verdad es el backend. */
export const loginSchema = z.object({
  email: z.email('Ingresá un email válido'),
  password: z.string().min(1, 'Ingresá tu contraseña'),
})

export type LoginForm = z.infer<typeof loginSchema>
