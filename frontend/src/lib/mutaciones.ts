import { type QueryKey, useMutation, useQueryClient } from '@tanstack/react-query'

import { notificar } from './notificaciones'

interface Opciones<V, R> {
  mutationFn: (variables: V) => Promise<R>
  /** Query que se invalida al terminar bien, para refrescar el listado. */
  invalidar: QueryKey
  mensajeExito: (resultado: R) => string
  /** Algo más para hacer al terminar bien (antes del toast). */
  alTerminar?: (resultado: R) => void
}

/**
 * Mutation de una pantalla de gestión: al terminar bien muestra un toast de éxito e
 * invalida el listado. Los errores se muestran dentro del formulario o del diálogo
 * (errores por campo, reglas RN), así que no usan el toast global de error.
 */
export function useMutacionConAviso<V, R>({
  mutationFn,
  invalidar,
  mensajeExito,
  alTerminar,
}: Opciones<V, R>) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn,
    meta: { silenciarError: true },
    onSuccess: async (resultado) => {
      alTerminar?.(resultado)
      notificar.exito(mensajeExito(resultado))
      await queryClient.invalidateQueries({ queryKey: invalidar })
    },
  })
}
