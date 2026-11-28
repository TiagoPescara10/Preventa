import type { Usuario } from '../types/usuario'
import { api, refrescarAccessToken, RUTAS_AUTH, setAccessToken } from './client'

export interface Credenciales {
  email: string
  password: string
}

/** POST /auth/login/ -> access token en el body, refresh token como cookie httpOnly. */
export interface RespuestaLogin {
  access: string
  usuario: Usuario
}

/** Inicia sesión y guarda el access token en memoria. */
export async function login(credenciales: Credenciales): Promise<RespuestaLogin> {
  const { data } = await api.post<RespuestaLogin>(RUTAS_AUTH.login, credenciales, {
    sinRefresh: true,
  })
  setAccessToken(data.access)
  return data
}

/** Revoca la cookie del refresh. La sesión local se limpia aunque la request falle. */
export async function logout(): Promise<void> {
  try {
    await api.post(RUTAS_AUTH.logout, null, { sinRefresh: true })
  } finally {
    setAccessToken(null)
  }
}

/** Obtiene un access token nuevo con la cookie del refresh. Devuelve el token nuevo. */
export function refresh(): Promise<string> {
  return refrescarAccessToken()
}

/** GET /auth/me/ -> el usuario autenticado. */
export async function me(): Promise<Usuario> {
  const { data } = await api.get<Usuario>(RUTAS_AUTH.me)
  return data
}
