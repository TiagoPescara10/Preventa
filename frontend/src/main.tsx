import './lib/zod'
import './index.css'

import { QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router'

import { Notificaciones } from './components/ui/Notificaciones'
import { AuthProvider } from './features/auth/AuthProvider'
import { crearQueryClient } from './lib/queryClient'
import { router } from './routes/router'

const queryClient = crearQueryClient()

// La sesión expirada la maneja AuthProvider: limpia el usuario y la caché, y
// ProtectedRoute redirige a /login.
createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <RouterProvider router={router} />
      </AuthProvider>
      <Notificaciones />
    </QueryClientProvider>
  </StrictMode>,
)
