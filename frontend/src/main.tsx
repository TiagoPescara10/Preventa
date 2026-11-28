import './index.css'

import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router'

import { onSesionExpirada } from './api/client'
import { Notificaciones } from './components/ui/Notificaciones'
import { MENSAJES } from './lib/errores'
import { notificar } from './lib/notificaciones'
import { crearQueryClient } from './lib/queryClient'
import { router } from './routes/router'

const queryClient = crearQueryClient()

// El refresh token ya no es válido: se descarta la caché y se va a /login.
onSesionExpirada(() => {
  queryClient.clear()
  if (router.state.location.pathname !== '/login') {
    notificar.advertencia(MENSAJES.noAutenticado)
    void router.navigate('/login', { replace: true })
  }
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
      <Notificaciones />
    </QueryClientProvider>
  </StrictMode>,
)
