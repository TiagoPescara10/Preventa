import { createBrowserRouter, Outlet, type RouteObject } from 'react-router'

import { Proximamente } from '../components/ui/Proximamente'
import { LoginPage } from '../features/auth/LoginPage'
import { CarritoProvider } from '../features/carrito/CarritoProvider'
import { diferida } from './cargaDiferida'
import { Inicio } from './Inicio'
import { LayoutPrivado } from './LayoutPrivado'
import { rolesConAcceso, type Seccion, type SeccionId, SECCIONES } from './navegacion'
import { ProtectedRoute } from './ProtectedRoute'

// Pantallas que se descargan al entrar (el login y el inicio van en el bundle inicial).
const ConfirmacionPage = diferida(() =>
  import('../features/pedidos/ConfirmacionPage').then((m) => m.ConfirmacionPage),
)
const DetallePedidoPage = diferida(() =>
  import('../features/pedidos/DetallePedidoPage').then((m) => m.DetallePedidoPage),
)
const ModificarPedidoPage = diferida(() =>
  import('../features/pedidos/ModificarPedidoPage').then((m) => m.ModificarPedidoPage),
)
const NuevoPedidoPage = diferida(() =>
  import('../features/pedidos/NuevoPedidoPage').then((m) => m.NuevoPedidoPage),
)
const ConsolidadoPage = diferida(() =>
  import('../features/panel/ConsolidadoPage').then((m) => m.ConsolidadoPage),
)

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

const rutasDeLaApp: RouteObject[] = [
  { path: '/', element: <Inicio /> },
  { path: '/login', element: <LoginPage /> },
  {
    element: <LayoutPrivado />,
    children: [
      ...rutasDeSecciones,
      // Detalle de un pedido propio (HU-10). El menú marca "Mis pedidos" como activo.
      {
        path: '/mis-pedidos/:id',
        element: (
          <ProtectedRoute roles={rolesConAcceso('misPedidos')}>
            <DetallePedidoPage />
          </ProtectedRoute>
        ),
      },
      // Modificar un pedido (HU-12): el CLIENTE el suyo; ADMIN y OPERADOR, cualquiera.
      {
        path: '/mis-pedidos/:id/modificar',
        element: (
          <ProtectedRoute roles={rolesConAcceso('misPedidos')}>
            <ModificarPedidoPage />
          </ProtectedRoute>
        ),
      },
      // Pedido a nombre de un cliente (HU-11), su confirmación y el detalle para la
      // distribuidora. El menú marca "Pedidos" como activo.
      {
        path: '/pedidos/nuevo',
        element: (
          <ProtectedRoute roles={rolesConAcceso('pedidos')}>
            <NuevoPedidoPage />
          </ProtectedRoute>
        ),
      },
      {
        path: '/pedidos/nuevo/confirmado/:id',
        element: (
          <ProtectedRoute roles={rolesConAcceso('pedidos')}>
            <ConfirmacionPage perspectiva="distribuidora" />
          </ProtectedRoute>
        ),
      },
      {
        path: '/pedidos/:id',
        element: (
          <ProtectedRoute roles={rolesConAcceso('pedidos')}>
            <DetallePedidoPage perspectiva="distribuidora" />
          </ProtectedRoute>
        ),
      },
      {
        path: '/pedidos/:id/modificar',
        element: (
          <ProtectedRoute roles={rolesConAcceso('pedidos')}>
            <ModificarPedidoPage perspectiva="distribuidora" />
          </ProtectedRoute>
        ),
      },
      // Consolidado de armado (HU-16), desde el panel. El menú marca "Panel" como activo.
      {
        path: '/panel/consolidado',
        element: (
          <ProtectedRoute roles={rolesConAcceso('panel')}>
            <ConsolidadoPage />
          </ProtectedRoute>
        ),
      },
      // Confirmación de un pedido recién hecho (#62): la ven quienes tienen el carrito.
      {
        path: '/carrito/confirmado/:id',
        element: (
          <ProtectedRoute roles={rolesConAcceso('carrito')}>
            <ConfirmacionPage />
          </ProtectedRoute>
        ),
      },
    ],
  },
  { path: '*', element: <Inicio /> },
]

/**
 * Todas las rutas bajo el carrito: así el indicador del encabezado, el catálogo y la
 * pantalla del carrito comparten el mismo estado (necesita la sesión de AuthProvider).
 */
export const rutas: RouteObject[] = [
  {
    element: (
      <CarritoProvider>
        <Outlet />
      </CarritoProvider>
    ),
    children: rutasDeLaApp,
  },
]

export const router = createBrowserRouter(rutas)
