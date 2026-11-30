import { keepPreviousData, useQuery } from '@tanstack/react-query'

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
import { useMutacionConAviso } from '../../lib/mutaciones'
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

/** Al terminar bien: toast, refresco del listado y, si el admin se editó a sí mismo, la sesión. */
function useMutacionUsuario<V>(
  mutationFn: (variables: V) => Promise<UsuarioAdmin>,
  mensajeExito: (usuario: UsuarioAdmin) => string,
) {
  const { actualizarUsuario } = useAuth()
  return useMutacionConAviso({
    mutationFn,
    invalidar: CLAVE_USUARIOS,
    mensajeExito,
    // Si el admin se editó a sí mismo, el encabezado se actualiza sin recargar.
    alTerminar: actualizarUsuario,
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
