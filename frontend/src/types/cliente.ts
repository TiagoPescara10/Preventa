import type { ListaPreciosResumen } from './catalogo'

/** Zona dentro de otro recurso (cliente, comercio del usuario). */
export interface ZonaResumen {
  id: number
  nombre: string
}

/** Comercio dentro de otro recurso: el `cliente` de un usuario o el `comercio` de /me. */
export interface ComercioResumen {
  id: number
  nombre_fantasia: string
  zona: ZonaResumen
}

/** Cliente (comercio) tal como lo devuelve /api/v1/clientes/. */
export interface Cliente {
  id: number
  razon_social: string
  nombre_fantasia: string
  /** Normalizado: XX-XXXXXXXX-X. */
  cuit: string
  direccion: string
  localidad: string
  telefono: string
  zona: ZonaResumen
  lista_precios: ListaPreciosResumen
  activo: boolean
  creado_en: string
  actualizado_en: string
}
