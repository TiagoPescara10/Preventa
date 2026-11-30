import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  activarCategoria,
  crearCategoria,
  type DatosCategoria,
  desactivarCategoria,
  editarCategoria,
  type FiltrosCategorias,
  listarCategorias,
} from '../../api/categorias'
import {
  activarProducto,
  actualizarStock,
  crearProducto,
  type DatosCrearProducto,
  type DatosProducto,
  desactivarProducto,
  editarProducto,
  type FiltrosProductos,
  listarProductos,
} from '../../api/productos'
import { useMutacionConAviso } from '../../lib/mutaciones'

export const CLAVE_PRODUCTOS = ['productos'] as const
export const CLAVE_CATEGORIAS = ['categorias'] as const

/** Listado paginado. Mientras carga otra página o filtro, mantiene los datos anteriores. */
export function useProductos(filtros: FiltrosProductos) {
  return useQuery({
    queryKey: [...CLAVE_PRODUCTOS, filtros],
    queryFn: () => listarProductos(filtros),
    placeholderData: keepPreviousData,
    // El error se muestra en la pantalla, no como toast.
    meta: { silenciarError: true },
  })
}

export function useCategorias(filtros: FiltrosCategorias) {
  return useQuery({
    queryKey: [...CLAVE_CATEGORIAS, filtros],
    queryFn: () => listarCategorias(filtros),
    placeholderData: keepPreviousData,
    meta: { silenciarError: true },
  })
}

export function useCrearProducto() {
  return useMutacionConAviso({
    mutationFn: (datos: DatosCrearProducto) => crearProducto(datos),
    invalidar: CLAVE_PRODUCTOS,
    mensajeExito: (p) => `Producto ${p.nombre} creado.`,
  })
}

export function useEditarProducto() {
  return useMutacionConAviso({
    mutationFn: ({ id, datos }: { id: number; datos: Partial<DatosProducto> }) =>
      editarProducto(id, datos),
    invalidar: CLAVE_PRODUCTOS,
    mensajeExito: (p) => `Cambios de ${p.nombre} guardados.`,
  })
}

export function useActualizarStock() {
  return useMutacionConAviso({
    mutationFn: ({ id, stock }: { id: number; stock: number }) => actualizarStock(id, stock),
    invalidar: CLAVE_PRODUCTOS,
    mensajeExito: (p) => `Stock de ${p.nombre} actualizado: ${p.stock_disponible}.`,
  })
}

export function useCambiarEstadoProducto() {
  return useMutacionConAviso({
    mutationFn: ({ id, activar }: { id: number; activar: boolean }) =>
      activar ? activarProducto(id) : desactivarProducto(id),
    invalidar: CLAVE_PRODUCTOS,
    mensajeExito: (p) => `Producto ${p.nombre} ${p.activo ? 'activado' : 'desactivado'}.`,
  })
}

/** Los productos muestran el nombre de su categoría: al cambiar una, se refrescan también. */
function useRefrescarProductos() {
  const queryClient = useQueryClient()
  return () => void queryClient.invalidateQueries({ queryKey: CLAVE_PRODUCTOS })
}

export function useCrearCategoria() {
  return useMutacionConAviso({
    mutationFn: (datos: DatosCategoria) => crearCategoria(datos),
    invalidar: CLAVE_CATEGORIAS,
    mensajeExito: (c) => `Categoría ${c.nombre} creada.`,
  })
}

export function useEditarCategoria() {
  const refrescarProductos = useRefrescarProductos()
  return useMutacionConAviso({
    mutationFn: ({ id, datos }: { id: number; datos: Partial<DatosCategoria> }) =>
      editarCategoria(id, datos),
    invalidar: CLAVE_CATEGORIAS,
    alTerminar: refrescarProductos,
    mensajeExito: (c) => `Cambios de ${c.nombre} guardados.`,
  })
}

export function useCambiarEstadoCategoria() {
  return useMutacionConAviso({
    mutationFn: ({ id, activar }: { id: number; activar: boolean }) =>
      activar ? activarCategoria(id) : desactivarCategoria(id),
    invalidar: CLAVE_CATEGORIAS,
    mensajeExito: (c) => `Categoría ${c.nombre} ${c.activo ? 'activada' : 'desactivada'}.`,
  })
}
