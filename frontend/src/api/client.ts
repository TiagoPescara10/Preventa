import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'

/**
 * Instancia de axios compartida por toda la app.
 *
 * - El access token vive solo en memoria (nunca en localStorage).
 * - El refresh token es una cookie httpOnly, por eso las requests usan `withCredentials`.
 * - Ante un 401, el interceptor de respuesta refresca el access token una vez y
 *   reintenta la request. Los 401 simultáneos comparten un único refresh. Si el refresh
 *   falla, se limpia la sesión y se avisa a los listeners de `onSesionExpirada`.
 */

declare module 'axios' {
  interface AxiosRequestConfig {
    /** No intentar el refresh ante un 401 (endpoints de login, refresh y logout). */
    sinRefresh?: boolean
  }
  interface InternalAxiosRequestConfig {
    /** Se marca en la request reintentada para no refrescarla nunca dos veces. */
    _reintentado?: boolean
    /** Access token con el que se envió la request. */
    _tokenEnviado?: string | null
  }
}

export const RUTAS_AUTH = {
  login: '/auth/login/',
  refresh: '/auth/refresh/',
  logout: '/auth/logout/',
  me: '/auth/me/',
} as const

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
  withCredentials: true,
  headers: { 'Content-Type': 'application/json' },
})

// --- Access token (solo en memoria) -----------------------------------------

let accessToken: string | null = null

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string | null) {
  accessToken = token
}

// --- Aviso de sesión expirada -----------------------------------------------

type ListenerSesion = () => void
const listenersSesion = new Set<ListenerSesion>()

/** Se suscribe a "no se pudo refrescar la sesión". Devuelve la función para desuscribirse. */
export function onSesionExpirada(listener: ListenerSesion): () => void {
  listenersSesion.add(listener)
  return () => listenersSesion.delete(listener)
}

function avisarSesionExpirada() {
  listenersSesion.forEach((listener) => listener())
}

// --- Refresh (uno solo a la vez) ---------------------------------------------

let refreshEnCurso: Promise<string> | null = null

/**
 * Obtiene un access token nuevo con la cookie del refresh y lo guarda en memoria.
 * Las llamadas hechas mientras hay un refresh en curso reutilizan la misma promesa.
 */
export function refrescarAccessToken(): Promise<string> {
  refreshEnCurso ??= api
    .post<{ access: string }>(RUTAS_AUTH.refresh, null, { sinRefresh: true })
    .then(({ data }) => {
      setAccessToken(data.access)
      return data.access
    })
    .finally(() => {
      refreshEnCurso = null
    })
  return refreshEnCurso
}

// --- Interceptors -------------------------------------------------------------

api.interceptors.request.use((config) => {
  config._tokenEnviado = accessToken
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }
  return config
})

api.interceptors.response.use(undefined, async (error: unknown) => {
  if (!(error instanceof AxiosError) || error.response?.status !== 401 || !error.config) {
    throw error
  }

  const config: InternalAxiosRequestConfig = error.config
  if (config.sinRefresh || config._reintentado) {
    throw error
  }
  config._reintentado = true

  // Otra request ya refrescó el token mientras esta estaba en curso: solo reintentar.
  if (accessToken && accessToken !== config._tokenEnviado) {
    return api(config)
  }

  try {
    await refrescarAccessToken()
  } catch {
    setAccessToken(null)
    avisarSesionExpirada()
    throw error
  }
  return api(config)
})
