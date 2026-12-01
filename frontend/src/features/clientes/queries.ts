import { keepPreviousData, useQuery } from '@tanstack/react-query'

import {
  activarCliente,
  crearCliente,
  type DatosCliente,
  desactivarCliente,
  editarCliente,
  type FiltrosClientes,
  listarClientes,
  obtenerCliente,
} from '../../api/clientes'
import { useMutacionConAviso } from '../../lib/mutaciones'

export const CLAVE_CLIENTES = ['clientes'] as const

/** Listado paginado. Mientras carga otra página o filtro, mantiene los datos anteriores. */
export function useClientes(filtros: FiltrosClientes) {
  return useQuery({
    queryKey: [...CLAVE_CLIENTES, filtros],
    queryFn: () => listarClientes(filtros),
    placeholderData: keepPreviousData,
    // El error se muestra en la pantalla, no como toast.
    meta: { silenciarError: true },
  })
}

/** Un comercio por id (por ejemplo, el elegido para cargarle un pedido). */
export function useCliente(id: number | null) {
  return useQuery({
    queryKey: [...CLAVE_CLIENTES, 'detalle', id],
    queryFn: () => obtenerCliente(id!),
    enabled: id !== null,
    meta: { silenciarError: true },
  })
}

export function useCrearCliente() {
  return useMutacionConAviso({
    mutationFn: (datos: DatosCliente) => crearCliente(datos),
    invalidar: CLAVE_CLIENTES,
    mensajeExito: (c) => `Cliente ${c.nombre_fantasia} creado.`,
  })
}

export function useEditarCliente() {
  return useMutacionConAviso({
    mutationFn: ({ id, datos }: { id: number; datos: Partial<DatosCliente> }) =>
      editarCliente(id, datos),
    invalidar: CLAVE_CLIENTES,
    mensajeExito: (c) => `Cambios de ${c.nombre_fantasia} guardados.`,
  })
}

export function useCambiarEstadoCliente() {
  return useMutacionConAviso({
    mutationFn: ({ id, activar }: { id: number; activar: boolean }) =>
      activar ? activarCliente(id) : desactivarCliente(id),
    invalidar: CLAVE_CLIENTES,
    mensajeExito: (c) => `Cliente ${c.nombre_fantasia} ${c.activo ? 'activado' : 'desactivado'}.`,
  })
}
