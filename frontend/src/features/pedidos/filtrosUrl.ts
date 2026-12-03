import type { EstadoPedido } from '../../types/pedido'
import { esEstadoPedido } from './estados'

/**
 * Lectura de los filtros guardados en la URL (?fecha=, ?zona=, ?estado=...). Un valor
 * inválido (editado a mano, un enlace viejo) se ignora en vez de mandarlo al backend.
 */

/** Una fecha YYYY-MM-DD que existe en el calendario. */
export function fechaDeUrl(valor: string | null): string | undefined {
  if (!valor || !/^\d{4}-\d{2}-\d{2}$/.test(valor)) return undefined
  const fecha = new Date(`${valor}T12:00:00Z`)
  return !Number.isNaN(fecha.getTime()) && fecha.toISOString().startsWith(valor) ? valor : undefined
}

/** Un id entero positivo. */
export function idDeUrl(valor: string | null): number | undefined {
  return valor && /^\d+$/.test(valor) && Number(valor) > 0 ? Number(valor) : undefined
}

export function estadoDeUrl(valor: string | null): EstadoPedido | undefined {
  return esEstadoPedido(valor) ? valor : undefined
}

/**
 * Copia de `params` con `nombre` cambiado (o quitado si `valor` está vacío). Cualquier
 * cambio de filtro vuelve a la primera página.
 */
export function conFiltro(
  params: URLSearchParams,
  nombre: string,
  valor: string | number | undefined | null,
): URLSearchParams {
  const nuevos = new URLSearchParams(params)
  if (valor === undefined || valor === null || valor === '') nuevos.delete(nombre)
  else nuevos.set(nombre, String(valor))
  if (nombre !== 'page') nuevos.delete('page')
  return nuevos
}
