import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  activarUsuario,
  crearUsuario,
  type DatosCrearUsuario,
  type DatosEditarUsuario,
  desactivarUsuario,
  editarUsuario,
  type FiltrosUsuarios,
  listarUsuarios,
} from '../../api/usuarios'
import { useAuth } from '../../hooks/useAuth'
import { notificar } from '../../lib/notificaciones'
import type { UsuarioAdmin } from '../../types/usuario'

export const CLAVE_USUARIOS = ['usuarios'] as const

/** Listado paginado. Mientras carga otra página o filtro, mantiene los datos anteriores. */
export function useUsuarios(filtros: FiltrosUsuarios) {
  return useQuery({
    queryKey: [...CLAVE_USUARIOS, filtros],
    queryFn: () => listarUsuarios(filtros),
    placeholderData: keepPreviousData,
    // El error se muestra en la pantalla, no como toast.
    meta: { silenciarError: true },
  })
}

/**
 * Las mutations muestran sus errores dentro del formulario o del diálogo
 * (errores por campo y RN-15), así que no usan el toast global de error.
 */
function useMutacionUsuario<V>(
  mutationFn: (variables: V) => Promise<UsuarioAdmin>,
  mensajeExito: (usuario: UsuarioAdmin) => string,
) {
  const queryClient = useQueryClient()
  const { actualizarUsuario } = useAuth()
  return useMutation({
    mutationFn,
    meta: { silenciarError: true },
    onSuccess: async (usuario) => {
      // Si el admin se editó a sí mismo, el encabezado se actualiza sin recargar.
      actualizarUsuario(usuario)
      notificar.exito(mensajeExito(usuario))
      await queryClient.invalidateQueries({ queryKey: CLAVE_USUARIOS })
    },
  })
}

export function useCrearUsuario() {
  return useMutacionUsuario(
    (datos: DatosCrearUsuario) => crearUsuario(datos),
    (u) => `Usuario ${u.email} creado.`,
  )
}

export function useEditarUsuario() {
  return useMutacionUsuario(
    ({ id, datos }: { id: number; datos: DatosEditarUsuario }) => editarUsuario(id, datos),
    (u) => `Cambios de ${u.email} guardados.`,
  )
}

export function useCambiarEstadoUsuario() {
  return useMutacionUsuario(
    ({ id, activar }: { id: number; activar: boolean }) =>
      activar ? activarUsuario(id) : desactivarUsuario(id),
    (u) => `Usuario ${u.email} ${u.activo ? 'activado' : 'desactivado'}.`,
  )
}
