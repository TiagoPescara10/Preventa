import { keepPreviousData, useQuery } from '@tanstack/react-query'

import {
  activarLista,
  type CambioPrecio,
  crearLista,
  type DatosLista,
  desactivarLista,
  editarLista,
  type FiltrosListas,
  type FiltrosPrecios,
  guardarPrecios,
  listarListas,
  listarPrecios,
  obtenerLista,
} from '../../api/listasPrecios'
import { useMutacionConAviso } from '../../lib/mutaciones'

export const CLAVE_LISTAS = ['listas-precios'] as const

/** Listado de listas. Al cambiar el filtro mantiene los datos anteriores mientras carga. */
export function useListasPrecios(
  filtros: FiltrosListas,
  { habilitada = true }: { habilitada?: boolean } = {},
) {
  return useQuery({
    queryKey: [...CLAVE_LISTAS, filtros],
    queryFn: () => listarListas(filtros),
    enabled: habilitada,
    placeholderData: keepPreviousData,
    // El error se muestra en la pantalla, no como toast.
    meta: { silenciarError: true },
  })
}

/** Una lista (para el encabezado de sus precios). */
export function useLista(id: number) {
  return useQuery({
    queryKey: [...CLAVE_LISTAS, id],
    queryFn: () => obtenerLista(id),
    meta: { silenciarError: true },
  })
}

/** Precios de una lista (todos los productos), paginado. */
export function usePreciosDeLista(id: number, filtros: FiltrosPrecios) {
  return useQuery({
    queryKey: [...CLAVE_LISTAS, id, 'precios', filtros],
    queryFn: () => listarPrecios(id, filtros),
    placeholderData: keepPreviousData,
    meta: { silenciarError: true },
  })
}

export function useCrearLista() {
  return useMutacionConAviso({
    mutationFn: (datos: DatosLista) => crearLista(datos),
    invalidar: CLAVE_LISTAS,
    mensajeExito: (l) => `Lista ${l.nombre} creada.`,
  })
}

export function useEditarLista() {
  return useMutacionConAviso({
    mutationFn: ({ id, datos }: { id: number; datos: Partial<DatosLista> }) =>
      editarLista(id, datos),
    invalidar: CLAVE_LISTAS,
    mensajeExito: (l) => `Cambios de ${l.nombre} guardados.`,
  })
}

export function useCambiarEstadoLista() {
  return useMutacionConAviso({
    mutationFn: ({ id, activar }: { id: number; activar: boolean }) =>
      activar ? activarLista(id) : desactivarLista(id),
    invalidar: CLAVE_LISTAS,
    mensajeExito: (l) => `Lista ${l.nombre} ${l.activo ? 'activada' : 'desactivada'}.`,
  })
}

/** Plural simple para los avisos: "1 precio", "3 precios". */
function cantidad(n: number, singular: string, plural: string) {
  return `${n} ${n === 1 ? singular : plural}`
}

export function useGuardarPrecios() {
  return useMutacionConAviso({
    mutationFn: ({ id, cambios }: { id: number; cambios: CambioPrecio[] }) =>
      guardarPrecios(id, cambios),
    invalidar: CLAVE_LISTAS,
    mensajeExito: ({ guardados, quitados }) => {
      const partes = []
      if (guardados) partes.push(cantidad(guardados, 'precio guardado', 'precios guardados'))
      if (quitados) partes.push(cantidad(quitados, 'producto quitado', 'productos quitados'))
      return `${partes.join(' y ')}.`.replace(/^./, (c) => c.toUpperCase())
    },
  })
}
