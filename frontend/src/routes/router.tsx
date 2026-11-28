import { createBrowserRouter, type RouteObject } from 'react-router'

import { LoginPage } from '../features/auth/LoginPage'
import { CatalogoPage } from '../features/catalogo/CatalogoPage'
import { PanelPage } from '../features/panel/PanelPage'
import { MisPedidosPage } from '../features/pedidos/MisPedidosPage'
import { Inicio } from './Inicio'
import { LayoutPrivado } from './LayoutPrivado'
import { ProtectedRoute } from './ProtectedRoute'

export const rutas: RouteObject[] = [
  { path: '/', element: <Inicio /> },
  { path: '/login', element: <LoginPage /> },
  {
    element: <LayoutPrivado />,
    children: [
      {
        path: '/catalogo',
        element: (
          <ProtectedRoute roles={['ADMIN', 'OPERADOR', 'CLIENTE']}>
            <CatalogoPage />
          </ProtectedRoute>
        ),
      },
      {
        path: '/mis-pedidos',
        element: (
          <ProtectedRoute roles={['CLIENTE']}>
            <MisPedidosPage />
          </ProtectedRoute>
        ),
      },
      {
        path: '/panel',
        element: (
          <ProtectedRoute roles={['ADMIN', 'OPERADOR']}>
            <PanelPage />
          </ProtectedRoute>
        ),
      },
    ],
  },
  { path: '*', element: <Inicio /> },
]

export const router = createBrowserRouter(rutas)
