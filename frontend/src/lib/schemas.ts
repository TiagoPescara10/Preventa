import { z } from 'zod'

import { analizarCuit, MENSAJES_CUIT } from './cuit'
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

/** Id del comercio como texto (valor del select); vacío si no hay. */
const cliente = z.string()

/** Un usuario Cliente necesita su comercio (HU-03); para los demás roles se ignora. */
function exigirComercio(datos: { rol: string; cliente: string }, ctx: z.RefinementCtx) {
  if (datos.rol === 'CLIENTE' && !datos.cliente) {
    ctx.addIssue({ code: 'custom', path: ['cliente'], message: 'Elegí el comercio del usuario' })
  }
}

/** Alta de usuario. La fortaleza de la contraseña la valida el backend con más reglas. */
export const usuarioCrearSchema = z
  .object({
    email: z.email('Ingresá un email válido'),
    nombre,
    rol,
    cliente,
    password: z.string().min(8, 'La contraseña debe tener al menos 8 caracteres'),
  })
  .superRefine(exigirComercio)

export type UsuarioCrearForm = z.infer<typeof usuarioCrearSchema>

/** Edición: nombre, rol y comercio (el email no se edita). */
export const usuarioEditarSchema = z.object({ nombre, rol, cliente }).superRefine(exigirComercio)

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

function texto(campo: string, maximo: number) {
  return z
    .string()
    .trim()
    .min(1, `Ingresá ${campo}`)
    .max(maximo, `No puede superar los ${maximo} caracteres`)
}

/** Alta y edición de cliente, con las mismas reglas que el backend (incluido el CUIT). */
export const clienteSchema = z.object({
  razon_social: texto('la razón social', 150),
  nombre_fantasia: texto('el nombre de fantasía', 150),
  cuit: z
    .string()
    .trim()
    .min(1, 'Ingresá el CUIT')
    .superRefine((valor, ctx) => {
      const resultado = analizarCuit(valor)
      if (!resultado.valido)
        ctx.addIssue({ code: 'custom', message: MENSAJES_CUIT[resultado.error] })
    }),
  direccion: texto('la dirección', 200),
  localidad: texto('la localidad', 100),
  telefono: texto('el teléfono', 30),
  /** Id de la zona como texto (valor del select). */
  zona: z.string().min(1, 'Elegí una zona'),
  /** Id de la lista de precios como texto (valor del select). */
  lista_precios: z.string().min(1, 'Elegí una lista de precios'),
})

export type ClienteForm = z.infer<typeof clienteSchema>

/** Alta y edición de categoría: nombre de hasta 100 caracteres, como el backend. */
export const categoriaSchema = z.object({
  nombre: texto('el nombre de la categoría', 100),
})

export type CategoriaForm = z.infer<typeof categoriaSchema>

/** Tope del stock en el backend (el entero de Postgres). */
export const STOCK_MAXIMO = 2_147_483_647

/** Stock como texto (valor del input): entero >= 0, sin decimales ni signo. */
const stock = z
  .string()
  .trim()
  .min(1, 'Ingresá el stock')
  .refine((v) => !v.startsWith('-'), 'El stock no puede ser negativo')
  .refine((v) => /^\d+$/.test(v), 'El stock tiene que ser un número entero')
  .refine((v) => Number(v) <= STOCK_MAXIMO, 'El stock es demasiado grande')

/**
 * Alta y edición de producto, con las mismas reglas que el backend. El stock inicial
 * solo se usa al crear; al editar el stock se cambia con "Actualizar stock".
 */
export const productoSchema = z.object({
  codigo: texto('el código', 30),
  nombre: texto('el nombre', 150),
  presentacion: texto('la presentación', 100),
  /** Id de la categoría como texto (valor del select). */
  categoria: z.string().min(1, 'Elegí una categoría'),
  stock_disponible: stock,
})

export type ProductoForm = z.infer<typeof productoSchema>

/** Modal "Actualizar stock": el nuevo valor absoluto. */
export const stockSchema = z.object({ stock_disponible: stock })

export type StockForm = z.infer<typeof stockSchema>

/** Alta y edición de lista de precios: nombre de hasta 100 caracteres, como el backend. */
export const listaSchema = z.object({
  nombre: texto('el nombre de la lista', 100),
})

export type ListaForm = z.infer<typeof listaSchema>
