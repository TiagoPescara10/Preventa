import { z } from 'zod'

/** Cantidades válidas de un renglón (RN-07): bultos enteros de 1 a 999. */
export const CANTIDAD_MINIMA = 1
export const CANTIDAD_MAXIMA = 999

/**
 * Un renglón del carrito. Guarda una copia de los datos del producto para mostrarlos sin
 * volver a pedir el catálogo. El precio es solo una estimación: el total real lo calcula
 * el servidor al confirmar (RN-08).
 */
export interface LineaCarrito {
  producto: number
  codigo: string
  nombre: string
  presentacion: string
  /** Precio de la lista al agregarlo, decimal con punto ("38500.00"). */
  precio: string
  cantidad: number
}

const esquemaLinea = z.object({
  producto: z.number().int().positive(),
  codigo: z.string(),
  nombre: z.string(),
  presentacion: z.string(),
  precio: z.string().regex(/^\d+(\.\d{1,2})?$/),
  cantidad: z.number().int().min(CANTIDAD_MINIMA).max(CANTIDAD_MAXIMA),
})

/** Clave por usuario: dos clientes en el mismo navegador no comparten carrito. */
export function claveCarrito(usuarioId: number): string {
  return `preventa:carrito:${usuarioId}`
}

/**
 * Lee el carrito guardado. Si no hay, si el navegador no deja leer (modo privado,
 * almacenamiento bloqueado) o si lo guardado está roto, devuelve un carrito vacío.
 * Descarta los renglones inválidos y los productos repetidos.
 */
export function leerCarrito(usuarioId: number): LineaCarrito[] {
  try {
    const crudo = localStorage.getItem(claveCarrito(usuarioId))
    if (!crudo) return []
    const datos: unknown = JSON.parse(crudo)
    if (!Array.isArray(datos)) return []
    const vistos = new Set<number>()
    const lineas: LineaCarrito[] = []
    for (const dato of datos) {
      const linea = esquemaLinea.safeParse(dato)
      if (linea.success && !vistos.has(linea.data.producto)) {
        vistos.add(linea.data.producto)
        lineas.push(linea.data)
      }
    }
    return lineas
  } catch {
    return []
  }
}

/** Guarda el carrito (lo borra si está vacío). Si el navegador no deja, sigue en memoria. */
export function guardarCarrito(usuarioId: number, lineas: LineaCarrito[]): void {
  try {
    if (lineas.length === 0) localStorage.removeItem(claveCarrito(usuarioId))
    else localStorage.setItem(claveCarrito(usuarioId), JSON.stringify(lineas))
  } catch {
    // Sin almacenamiento (cuota llena, modo privado): el carrito sigue funcionando en memoria.
  }
}

export function borrarCarrito(usuarioId: number): void {
  try {
    localStorage.removeItem(claveCarrito(usuarioId))
  } catch {
    // Nada que hacer: si no se pudo leer ni escribir, tampoco quedó nada guardado.
  }
}

/** Cantidad dentro de 1 a 999. */
export function acotarCantidad(cantidad: number): number {
  return Math.min(CANTIDAD_MAXIMA, Math.max(CANTIDAD_MINIMA, Math.trunc(cantidad)))
}

/** Monto en centavos, para sumar sin errores de coma flotante. */
export function aCentavos(precio: string): number {
  return Math.round(Number(precio) * 100)
}
