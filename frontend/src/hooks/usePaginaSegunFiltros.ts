import { useState } from 'react'

/**
 * Página actual de un listado paginado. Cualquier cambio de `claveFiltros` (búsqueda,
 * filtros) vuelve a la primera página.
 */
export function usePaginaSegunFiltros(claveFiltros: string) {
  const [pagina, setPagina] = useState(1)
  const [claveAnterior, setClaveAnterior] = useState(claveFiltros)
  if (claveAnterior !== claveFiltros) {
    setClaveAnterior(claveFiltros)
    setPagina(1)
  }
  return [pagina, setPagina] as const
}
