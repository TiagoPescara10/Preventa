import { keepPreviousData, useQuery } from '@tanstack/react-query'

import {
  activarZona,
  crearZona,
  type DatosZona,
  desactivarZona,
  editarZona,
  type FiltrosZonas,
  listarZonas,
} from '../../api/zonas'
import { useMutacionConAviso } from '../../lib/mutaciones'

export const CLAVE_ZONAS = ['zonas'] as const

/** Listado de zonas. Al cambiar el filtro mantiene los datos anteriores mientras carga. */
export function useZonas(filtros: FiltrosZonas) {
  return useQuery({
    queryKey: [...CLAVE_ZONAS, filtros],
    queryFn: () => listarZonas(filtros),
    placeholderData: keepPreviousData,
    // El error se muestra en la pantalla, no como toast.
    meta: { silenciarError: true },
  })
}

export function useCrearZona() {
  return useMutacionConAviso({
    mutationFn: (datos: DatosZona) => crearZona(datos),
    invalidar: CLAVE_ZONAS,
    mensajeExito: (z) => `Zona ${z.nombre} creada.`,
  })
}

export function useEditarZona() {
  return useMutacionConAviso({
    mutationFn: ({ id, datos }: { id: number; datos: Partial<DatosZona> }) => editarZona(id, datos),
    invalidar: CLAVE_ZONAS,
    mensajeExito: (z) => `Cambios de ${z.nombre} guardados.`,
  })
}

export function useCambiarEstadoZona() {
  return useMutacionConAviso({
    mutationFn: ({ id, activar }: { id: number; activar: boolean }) =>
      activar ? activarZona(id) : desactivarZona(id),
    invalidar: CLAVE_ZONAS,
    mensajeExito: (z) => `Zona ${z.nombre} ${z.activo ? 'activada' : 'desactivada'}.`,
  })
}
