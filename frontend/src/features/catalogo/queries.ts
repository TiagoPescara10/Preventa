import { keepPreviousData, useInfiniteQuery, useQuery } from '@tanstack/react-query'

import {
  type FiltrosCatalogo,
  listarCatalogo,
  listarCategoriasCatalogo,
  listarListasCatalogo,
} from '../../api/catalogo'

export const CLAVE_CATALOGO = ['catalogo'] as const

/**
 * Catálogo con "Cargar más": cada página se suma a las anteriores. Al cambiar un
 * filtro se muestran los resultados anteriores mientras carga el nuevo.
 */
export function useCatalogo(filtros: Omit<FiltrosCatalogo, 'page'>, habilitada = true) {
  return useInfiniteQuery({
    queryKey: [...CLAVE_CATALOGO, 'productos', filtros],
    queryFn: ({ pageParam }) => listarCatalogo({ ...filtros, page: pageParam }),
    initialPageParam: 1,
    getNextPageParam: (ultima, paginas) => (ultima.next ? paginas.length + 1 : undefined),
    enabled: habilitada,
    placeholderData: keepPreviousData,
    // Los errores (incluido el 403 de RN-09) se muestran en la pantalla, no como toast.
    meta: { silenciarError: true },
  })
}

export function useCategoriasCatalogo(lista: number | undefined, habilitada = true) {
  return useQuery({
    queryKey: [...CLAVE_CATALOGO, 'categorias', lista ?? null],
    queryFn: () => listarCategoriasCatalogo(lista),
    enabled: habilitada,
    meta: { silenciarError: true },
  })
}

/** Listas para el selector (solo ADMIN y OPERADOR). */
export function useListasCatalogo(habilitada: boolean) {
  return useQuery({
    queryKey: [...CLAVE_CATALOGO, 'listas'],
    queryFn: listarListasCatalogo,
    enabled: habilitada,
    meta: { silenciarError: true },
  })
}
