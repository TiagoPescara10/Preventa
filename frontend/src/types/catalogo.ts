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

/** Lista de precios tal como la devuelve /api/v1/listas-precios/. */
export interface ListaPrecios {
  id: number
  nombre: string
  activo: boolean
  creado_en: string
  actualizado_en: string
}

/** Lista de precios dentro de otro recurso (cliente). */
export interface ListaPreciosResumen {
  id: number
  nombre: string
}

/** Un producto con su precio en una lista: null si no está en la lista. */
export interface PrecioDeLista {
  producto: Producto
  /** Decimal como texto, por ejemplo "38500.00". */
  precio: string | null
}

/** Producto del catálogo para armar pedidos (/api/v1/catalogo/). */
export interface ItemCatalogo {
  id: number
  codigo: string
  nombre: string
  presentacion: string
  categoria: CategoriaResumen
  /** Precio en la lista del catálogo, decimal con punto ("38500.00"). */
  precio: string
  hay_stock: boolean
  /** Cantidad en stock: solo la reciben ADMIN y OPERADOR. */
  stock_disponible?: number
}

/** Lista para el selector del catálogo (/api/v1/catalogo/listas/). */
export interface ListaDelCatalogo {
  id: number
  nombre: string
  activo: boolean
}
