import type { ComponentType } from 'react'

import type { Rol } from '../types/usuario'
import { diferida } from './cargaDiferida'

// Cada pantalla se descarga al entrar a su sección (ver cargaDiferida.ts).
const CarritoPage = diferida(() =>
  import('../features/carrito/CarritoPage').then((m) => m.CarritoPage),
)
const CatalogoPage = diferida(() =>
  import('../features/catalogo/CatalogoPage').then((m) => m.CatalogoPage),
)
const ClientesPage = diferida(() =>
  import('../features/clientes/ClientesPage').then((m) => m.ClientesPage),
)
const ListasPreciosPage = diferida(() =>
  import('../features/listasPrecios/ListasPreciosPage').then((m) => m.ListasPreciosPage),
)
const ProductosPage = diferida(() =>
  import('../features/productos/ProductosPage').then((m) => m.ProductosPage),
)
const PanelPage = diferida(() => import('../features/panel/PanelPage').then((m) => m.PanelPage))
const MisPedidosPage = diferida(() =>
  import('../features/pedidos/MisPedidosPage').then((m) => m.MisPedidosPage),
)
const PedidosPage = diferida(() =>
  import('../features/pedidos/PedidosPage').then((m) => m.PedidosPage),
)
const UsuariosPage = diferida(() =>
  import('../features/usuarios/UsuariosPage').then((m) => m.UsuariosPage),
)
const ZonasPage = diferida(() => import('../features/zonas/ZonasPage').then((m) => m.ZonasPage))

/**
 * Configuración única de la navegación: de acá salen el menú de cada rol y la
 * protección de las rutas. Una sección es accesible solo para los roles que la
 * tienen en su menú.
 */

export interface Seccion {
  ruta: string
  etiqueta: string
  /** Página de la sección. Sin página, se muestra el placeholder "Próximamente". */
  Pagina?: ComponentType
}

export const SECCIONES = {
  panel: { ruta: '/panel', etiqueta: 'Panel', Pagina: PanelPage },
  pedidos: { ruta: '/pedidos', etiqueta: 'Pedidos', Pagina: PedidosPage },
  // El CLIENTE ve su lista; ADMIN y OPERADOR eligen cualquier lista arriba.
  catalogo: { ruta: '/catalogo', etiqueta: 'Catálogo', Pagina: CatalogoPage },
  carrito: { ruta: '/carrito', etiqueta: 'Carrito', Pagina: CarritoPage },
  misPedidos: { ruta: '/mis-pedidos', etiqueta: 'Mis pedidos', Pagina: MisPedidosPage },
  clientes: { ruta: '/clientes', etiqueta: 'Clientes', Pagina: ClientesPage },
  zonas: { ruta: '/zonas', etiqueta: 'Zonas', Pagina: ZonasPage },
  productos: { ruta: '/productos', etiqueta: 'Productos', Pagina: ProductosPage },
  listasPrecios: {
    ruta: '/listas-precios',
    etiqueta: 'Listas de precios',
    Pagina: ListasPreciosPage,
  },
  usuarios: { ruta: '/usuarios', etiqueta: 'Usuarios', Pagina: UsuariosPage },
} satisfies Record<string, Seccion>

export type SeccionId = keyof typeof SECCIONES

/** Menú de cada rol, en orden. El primer item es la pantalla de inicio del rol. */
export const MENU_POR_ROL: Record<Rol, readonly SeccionId[]> = {
  ADMIN: [
    'panel',
    'pedidos',
    'catalogo',
    'clientes',
    'zonas',
    'productos',
    'listasPrecios',
    'usuarios',
  ],
  OPERADOR: ['panel', 'pedidos', 'catalogo', 'clientes', 'productos'],
  CLIENTE: ['catalogo', 'carrito', 'misPedidos'],
}

const ROLES = Object.keys(MENU_POR_ROL) as Rol[]

/** Roles que pueden entrar a una sección: los que la tienen en su menú. */
export function rolesConAcceso(id: SeccionId): Rol[] {
  return ROLES.filter((rol) => MENU_POR_ROL[rol].includes(id))
}

/** Items del menú de un rol. */
export function menuDe(rol: Rol): Seccion[] {
  return MENU_POR_ROL[rol].map((id) => SECCIONES[id])
}

/** Pantalla de inicio de cada rol: el primer item de su menú. */
export function inicioPorRol(rol: Rol): string {
  return SECCIONES[MENU_POR_ROL[rol][0]].ruta
}
