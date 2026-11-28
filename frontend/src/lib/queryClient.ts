import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query'

import { traducirError } from './errores'
import { notificar } from './notificaciones'

declare module '@tanstack/react-query' {
  interface Register {
    queryMeta: { silenciarError?: boolean }
    mutationMeta: { silenciarError?: boolean }
  }
}

/**
 * Toast de error global para queries y mutations.
 * Se omite cuando está `meta.silenciarError` (por ejemplo, un formulario que muestra los
 * errores por campo en línea) y ante un 401: la sesión expirada la maneja el listener
 * de onSesionExpirada.
 */
function mostrarError(error: unknown, meta?: { silenciarError?: boolean }) {
  if (meta?.silenciarError) return
  if (traducirError(error).status === 401) return
  notificar.error(error)
}

/** Reintenta solo los errores que pueden ser transitorios: errores de red y 5xx. */
function reintentar(intentos: number, error: unknown): boolean {
  const { status } = traducirError(error)
  const transitorio = status === null || status >= 500
  return transitorio && intentos < 2
}

export function crearQueryClient(): QueryClient {
  return new QueryClient({
    queryCache: new QueryCache({
      onError: (error, query) => mostrarError(error, query.meta),
    }),
    mutationCache: new MutationCache({
      onError: (error, _variables, _contexto, mutation) => mostrarError(error, mutation.meta),
    }),
    defaultOptions: {
      queries: { retry: reintentar, refetchOnWindowFocus: false },
      mutations: { retry: false },
    },
  })
}
