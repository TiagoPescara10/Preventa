import type { FilaConsolidado } from '../../types/pedido'

export interface Grupo {
  categoria: string
  bultos: number
  filas: FilaConsolidado[]
}

/** Las filas (ya ordenadas por categoría y nombre) agrupadas por categoría, en ese orden. */
export function agruparPorCategoria(filas: FilaConsolidado[]): Grupo[] {
  const grupos: Grupo[] = []
  for (const fila of filas) {
    const ultimo = grupos.at(-1)
    if (ultimo?.categoria === fila.categoria) {
      ultimo.filas.push(fila)
      ultimo.bultos += fila.bultos
    } else {
      grupos.push({ categoria: fila.categoria, bultos: fila.bultos, filas: [fila] })
    }
  }
  return grupos
}
