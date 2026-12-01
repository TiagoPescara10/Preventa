import type { ComponentType } from 'react'

import { CarritoPage } from '../features/carrito/CarritoPage'
import { CatalogoPage } from '../features/catalogo/CatalogoPage'
import { ClientesPage } from '../features/clientes/ClientesPage'
import { ListasPreciosPage } from '../features/listasPrecios/ListasPreciosPage'
import { ProductosPage } from '../features/productos/ProductosPage'
import { PanelPage } from '../features/panel/PanelPage'
import { MisPedidosPage } from '../features/pedidos/MisPedidosPage'
import { PedidosPage } from '../features/pedidos/PedidosPage'
import { UsuariosPage } from '../features/usuarios/UsuariosPage'
import { ZonasPage } from '../features/zonas/ZonasPage'
import type { Rol } from '../types/usuario'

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
