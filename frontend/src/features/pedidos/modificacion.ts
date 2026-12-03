import { z } from 'zod'

import { formatearFechaHora } from '../../lib/format'
import type { CambioDeCantidad, ItemPedido, Pedido, Perspectiva } from '../../types/pedido'
import type { LineaCarrito } from '../carrito/almacenamiento'

/**
 * Lógica pura de modificar y cancelar un pedido (HU-12 y HU-14): lo que comparten el
 * editor, el diálogo de cancelación y el detalle.
 */

export const MAXIMO_MOTIVO = 500

/** Lo que el editor le pasa al detalle si no pudo guardar porque pasó el corte (RN-03). */
export interface EstadoDetalle {
  noGuardado?: { mensaje: string; cambios: CambioDeCantidad[] }
}

/** Los ítems del pedido como renglones editables, con el precio que tienen hoy (RN-05). */
export function lineasDe(items: ItemPedido[]): LineaCarrito[] {
  return items.map((i) => ({
    producto: i.producto,
    codigo: i.codigo,
    nombre: i.nombre,
    presentacion: i.presentacion,
    precio: i.precio_unitario,
    cantidad: i.cantidad,
  }))
}

/**
 * Qué cambió entre los ítems del pedido y los renglones del editor, con el mismo formato
 * que guarda el backend en `modificaciones`: primero los renglones en orden, después los
 * productos quitados.
 */
export function cambiosEntre(items: ItemPedido[], lineas: LineaCarrito[]): CambioDeCantidad[] {
  const antes = new Map(items.map((i) => [i.producto, i]))
  const enEditor = new Set(lineas.map((l) => l.producto))
  const cambiados = lineas
    .filter((l) => antes.get(l.producto)?.cantidad !== l.cantidad)
    .map((l) => ({
      producto: l.producto,
      nombre: l.nombre,
      antes: antes.get(l.producto)?.cantidad ?? 0,
      despues: l.cantidad,
    }))
  const quitados = items
    .filter((i) => !enEditor.has(i.producto))
    .map((i) => ({ producto: i.producto, nombre: i.nombre, antes: i.cantidad, despues: 0 }))
  return [...cambiados, ...quitados]
}

function bultos(n: number): string {
  return `${n} ${n === 1 ? 'bulto' : 'bultos'}`
}

/** "Yerba: de 2 a 5 bultos", "Yerba: agregado, 3 bultos" o "Yerba: quitado (tenía 2 bultos)". */
export function describirCambio({ nombre, antes, despues }: CambioDeCantidad): string {
  if (antes === 0) return `${nombre}: agregado, ${bultos(despues)}`
  if (despues === 0) return `${nombre}: quitado (tenía ${bultos(antes)})`
  return `${nombre}: de ${antes} a ${bultos(despues)}`
}

/**
 * RN-11: el motivo es obligatorio pasado el corte o con el pedido en preparación. Solo el
 * ADMIN llega a cancelar en esos casos (`puede_cancelar`); el backend lo vuelve a validar.
 */
export function motivoObligatorio(pedido: Pedido, ahora = Date.now()): boolean {
  return pedido.estado === 'EN_PREPARACION' || ahora >= Date.parse(pedido.corte)
}

export function esquemaCancelacion(obligatorio: boolean) {
  return z.object({
    motivo: z
      .string()
      .max(MAXIMO_MOTIVO, `El motivo puede tener hasta ${MAXIMO_MOTIVO} caracteres.`)
      .refine((motivo) => !obligatorio || motivo.trim() !== '', {
        message:
          'Escribí el motivo: es obligatorio pasado el corte o con el pedido en preparación.',
      }),
  })
}

export type CancelacionForm = z.infer<ReturnType<typeof esquemaCancelacion>>

/**
 * Por qué un pedido CONFIRMADO o EN_PREPARACION ya no se puede modificar (RN-03), y qué se
 * puede hacer todavía (RN-11). null si se puede modificar o si el pedido ya siguió su
 * camino (despachado, entregado, cancelado): ahí el estado lo dice todo.
 */
export function avisoDeBloqueo(pedido: Pedido, perspectiva: Perspectiva): string | null {
  if (pedido.puede_modificar) return null
  const sujeto = perspectiva === 'cliente' ? 'Tu pedido' : 'El pedido'
  let causa
  if (pedido.estado === 'CONFIRMADO') {
    causa = `Ya pasó el corte (${formatearFechaHora(pedido.corte)})`
  } else if (pedido.estado === 'EN_PREPARACION') {
    causa = `${sujeto} ya está en preparación`
  } else {
    return null
  }
  if (perspectiva === 'cliente') {
    return `${causa}: ya no se puede modificar ni cancelar. Si necesitás cambiarlo, comunicate con la distribuidora.`
  }
  return pedido.puede_cancelar
    ? `${causa}: ya no se puede modificar. Todavía se puede cancelar, con el motivo.`
    : `${causa}: ya no se puede modificar, y solo un administrador puede cancelarlo.`
}
