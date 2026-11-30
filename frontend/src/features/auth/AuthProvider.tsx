import { useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from 'react'

import * as authApi from '../../api/auth'
import { onSesionExpirada } from '../../api/client'
import { MENSAJES } from '../../lib/errores'
import { notificar } from '../../lib/notificaciones'
import type { Usuario, UsuarioAdmin } from '../../types/usuario'
import { AuthContext, type AuthContextValue, type MotivoSinSesion } from './AuthContext'

interface Estado {
  usuario: Usuario | null
  cargando: boolean
  motivoSinSesion: MotivoSinSesion
}

/**
 * Estado de la sesión para toda la app.
 *
 * Al montarse intenta recuperar la sesión con la cookie del refresh y después /me.
 * Mientras tanto `cargando` es true, así las rutas muestran un estado de carga
 * en vez de la pantalla de login.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [estado, setEstado] = useState<Estado>({
    usuario: null,
    cargando: true,
    motivoSinSesion: 'sin-sesion',
  })

  // Para saber dentro del listener si había sesión, sin re-suscribirse en cada cambio.
  const usuarioRef = useRef<Usuario | null>(null)
  useEffect(() => {
    usuarioRef.current = estado.usuario
  }, [estado.usuario])

  useEffect(() => {
    let activo = true
    authApi
      .refresh()
      .then(() => authApi.me())
      .then((usuario) => {
        if (activo) setEstado({ usuario, cargando: false, motivoSinSesion: 'sin-sesion' })
      })
      .catch(() => {
        if (activo) setEstado({ usuario: null, cargando: false, motivoSinSesion: 'sin-sesion' })
      })
    return () => {
      activo = false
    }
  }, [])

  useEffect(
    () =>
      onSesionExpirada(() => {
        const habiaSesion = usuarioRef.current !== null
        queryClient.clear()
        setEstado({ usuario: null, cargando: false, motivoSinSesion: 'expirada' })
        if (habiaSesion) notificar.advertencia(MENSAJES.noAutenticado)
      }),
    [queryClient],
  )

  const login = useCallback(async (email: string, password: string) => {
    const { usuario } = await authApi.login({ email, password })
    setEstado({ usuario, cargando: false, motivoSinSesion: 'sin-sesion' })
    return usuario
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } catch {
      // La sesión local se cierra igual, pero la cookie puede seguir siendo válida.
      notificar.advertencia('No se pudo cerrar la sesión en el servidor.')
    } finally {
      queryClient.clear()
      setEstado({ usuario: null, cargando: false, motivoSinSesion: 'logout' })
    }
  }, [queryClient])

  const actualizarUsuario = useCallback((datos: Usuario | UsuarioAdmin) => {
    setEstado((previo) => {
      if (previo.usuario?.id !== datos.id) return previo
      const { id, email, nombre, rol } = datos
      // Gestión de usuarios lo llama `cliente`; /me, `comercio`. Es el mismo resumen.
      const comercio = 'cliente' in datos ? datos.cliente : datos.comercio
      return { ...previo, usuario: { id, email, nombre, rol, comercio } }
    })
  }, [])

  const valor = useMemo<AuthContextValue>(
    () => ({ ...estado, login, logout, actualizarUsuario }),
    [estado, login, logout, actualizarUsuario],
  )

  return <AuthContext value={valor}>{children}</AuthContext>
}
