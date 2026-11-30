/** Categoría dentro de un producto. */
export interface CategoriaResumen {
  id: number
  nombre: string
}

/** Categoría tal como la devuelve /api/v1/categorias/. */
export interface Categoria {
  id: number
  nombre: string
  activo: boolean
  creado_en: string
  actualizado_en: string
}

/** Producto tal como lo devuelve /api/v1/productos/. */
export interface Producto {
  id: number
  codigo: string
  nombre: string
  /** Por ejemplo "Bulto x10". */
  presentacion: string
  categoria: CategoriaResumen
  /** Entero >= 0. */
  stock_disponible: number
  activo: boolean
  creado_en: string
  actualizado_en: string
}
