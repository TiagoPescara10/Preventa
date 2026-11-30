/** Respuesta paginada de DRF (PageNumberPagination). */
export interface Paginado<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
