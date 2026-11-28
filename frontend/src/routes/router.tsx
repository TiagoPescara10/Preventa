import { createBrowserRouter, type RouteObject } from 'react-router'

import { Proximamente } from '../components/ui/Proximamente'
import { LoginPage } from '../features/auth/LoginPage'
import { Inicio } from './Inicio'
import { LayoutPrivado } from './LayoutPrivado'
import { rolesConAcceso, type Seccion, type SeccionId, SECCIONES } from './navegacion'
import { ProtectedRoute } from './ProtectedRoute'

/** Una ruta por sección, protegida con los roles que la tienen en su menú. */
const rutasDeSecciones: RouteObject[] = (Object.keys(SECCIONES) as SeccionId[]).map((id) => {
  const seccion: Seccion = SECCIONES[id]
  const { Pagina } = seccion
  return {
    path: seccion.ruta,
    element: (
      <ProtectedRoute roles={rolesConAcceso(id)}>
        {Pagina ? <Pagina /> : <Proximamente titulo={seccion.etiqueta} />}
      </ProtectedRoute>
    ),
  }
})

export const rutas: RouteObject[] = [
  { path: '/', element: <Inicio /> },
  { path: '/login', element: <LoginPage /> },
  { element: <LayoutPrivado />, children: rutasDeSecciones },
  { path: '*', element: <Inicio /> },
]

export const router = createBrowserRouter(rutas)
