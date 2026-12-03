import { AxiosError } from 'axios'

/** Un error de la API traducido a algo que se le puede mostrar al usuario. */
export interface ErrorTraducido {
  /** Mensaje principal, listo para un toast. */
  mensaje: string
  /** Status HTTP, o null para errores de red y errores que no son HTTP. */
  status: number | null
  /** Código de la regla de negocio (RN-xx) cuando el backend lo envía. */
  codigo?: string
  /**
   * Id del producto del ítem con problema, cuando el error es de un renglón de un pedido
   * (por ejemplo RN-06 sin stock suficiente). Sirve para marcar esa línea del carrito.
   */
  item?: number
  /**
   * Errores por campo de un 400, con el nombre del campo como clave.
   * Listos para el setError de React Hook Form.
   */
  campos?: Record<string, string[]>
}

export const MENSAJES = {
  red: 'No se pudo conectar con el servidor. Revisá tu conexión e intentá de nuevo.',
  timeout: 'El servidor tardó demasiado en responder. Intentá de nuevo.',
  datosInvalidos: 'Revisá los datos ingresados.',
  noAutenticado: 'Tu sesión expiró. Iniciá sesión de nuevo.',
  credenciales: 'Email o contraseña incorrectos.',
  sinPermiso: 'No tenés permiso para realizar esta acción.',
  noEncontrado: 'No encontramos lo que buscabas.',
  conflicto: 'La operación no se puede realizar en el estado actual.',
  demasiadosIntentos: 'Demasiados intentos. Esperá unos minutos y probá de nuevo.',
  servidor: 'Ocurrió un error en el servidor. Intentá de nuevo en unos minutos.',
  inesperado: 'Ocurrió un error inesperado.',
} as const

type Cuerpo = Record<string, unknown>

function esObjeto(valor: unknown): valor is Cuerpo {
  return typeof valor === 'object' && valor !== null && !Array.isArray(valor)
}

function texto(valor: unknown): string | undefined {
  return typeof valor === 'string' && valor.trim() ? valor : undefined
}

/** Aplana un valor de error de DRF (string, lista u objeto anidado) en una lista de mensajes. */
function aplanar(valor: unknown): string[] {
  if (typeof valor === 'string') return [valor]
  if (Array.isArray(valor)) return valor.flatMap(aplanar)
  if (esObjeto(valor)) return Object.values(valor).flatMap(aplanar)
  return []
}

interface ErrorDeRegla {
  codigo: string
  detalle: string
  item?: number
}

function errorDeRegla(cuerpo: unknown): ErrorDeRegla | undefined {
  if (!esObjeto(cuerpo)) return undefined
  const codigo = texto(cuerpo.codigo)
  const detalle = texto(cuerpo.detalle)
  if (!codigo || !detalle) return undefined
  return typeof cuerpo.item === 'number'
    ? { codigo, detalle, item: cuerpo.item }
    : { codigo, detalle }
}

/** Un error de regla traducido, con el ítem solo si el backend lo mandó. */
function deRegla(regla: ErrorDeRegla, status: number): ErrorTraducido {
  const { codigo, detalle, item } = regla
  return item === undefined
    ? { mensaje: detalle, status, codigo }
    : { mensaje: detalle, status, codigo, item }
}

function traducir400(cuerpo: unknown): ErrorTraducido {
  const regla = errorDeRegla(cuerpo)
  if (regla) return deRegla(regla, 400)

  if (Array.isArray(cuerpo) || typeof cuerpo === 'string') {
    return { mensaje: aplanar(cuerpo)[0] ?? MENSAJES.datosInvalidos, status: 400 }
  }
  if (!esObjeto(cuerpo)) return { mensaje: MENSAJES.datosInvalidos, status: 400 }

  const detalle = texto(cuerpo.detail)
  if (detalle) return { mensaje: detalle, status: 400 }

  const { non_field_errors: generales, ...resto } = cuerpo
  const campos: Record<string, string[]> = {}
  for (const [campo, valor] of Object.entries(resto)) {
    const mensajes = aplanar(valor)
    if (mensajes.length) campos[campo] = mensajes
  }

  const mensaje = aplanar(generales)[0] ?? MENSAJES.datosInvalidos
  return Object.keys(campos).length ? { mensaje, status: 400, campos } : { mensaje, status: 400 }
}

/**
 * Traduce cualquier error lanzado por el cliente de la API a un mensaje claro.
 *
 * - 400: regla de negocio `{codigo, detalle}` (con `item` si es de un renglón de un pedido)
 *   o errores por campo de DRF (`campos`)
 * - 401 / 403: el `detail` del backend (ya viene en español) o un mensaje genérico;
 *   un 403 de regla de negocio trae `{codigo, detalle}`
 * - 404: mensaje genérico, nunca revela si el recurso existe (RN-12)
 * - 409: regla de negocio `{codigo, detalle}`
 * - 5xx, errores de red y timeouts: mensajes genéricos
 */
export function traducirError(error: unknown): ErrorTraducido {
  if (!(error instanceof AxiosError)) {
    return { mensaje: MENSAJES.inesperado, status: null }
  }

  const respuesta = error.response
  if (!respuesta) {
    const esTimeout = error.code === AxiosError.ECONNABORTED || error.code === AxiosError.ETIMEDOUT
    return { mensaje: esTimeout ? MENSAJES.timeout : MENSAJES.red, status: null }
  }

  const { status, data } = respuesta
  const detalle = esObjeto(data) ? texto(data.detail) : undefined

  if (status === 400) return traducir400(data)
  if (status === 401) return { mensaje: detalle ?? MENSAJES.noAutenticado, status }
  if (status === 403) {
    // Una regla que impide el acceso (por ejemplo RN-09, comercio inactivo) trae {codigo, detalle}.
    const regla = errorDeRegla(data)
    if (regla) return deRegla(regla, status)
    return { mensaje: detalle ?? MENSAJES.sinPermiso, status }
  }
  if (status === 404) return { mensaje: MENSAJES.noEncontrado, status }
  if (status === 409) {
    const regla = errorDeRegla(data)
    return regla ? deRegla(regla, status) : { mensaje: detalle ?? MENSAJES.conflicto, status }
  }
  // Límite de intentos (por ahora, el del login): el backend dice cuánto esperar.
  if (status === 429) return { mensaje: detalle ?? MENSAJES.demasiadosIntentos, status }
  if (status >= 500) return { mensaje: MENSAJES.servidor, status }

  return { mensaje: detalle ?? MENSAJES.inesperado, status }
}
