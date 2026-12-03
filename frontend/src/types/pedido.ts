/** Estados del pedido (ver el diagrama de la especificación). */
export type EstadoPedido =
  'CONFIRMADO' | 'EN_PREPARACION' | 'DESPACHADO' | 'ENTREGADO' | 'NO_ENTREGADO' | 'CANCELADO'

/** Un renglón de un pedido. Los montos son decimales con punto ("38500.00"). */
export interface ItemPedido {
  /** Id del producto. */
  producto: number
  codigo: string
  nombre: string
  presentacion: string
  cantidad: number
  /** Copiado de la lista al confirmar (RN-05). */
  precio_unitario: string
  subtotal: string
}

export interface CambioDeEstado {
  /** null en el alta. */
  estado_anterior: EstadoPedido | null
  estado_nuevo: EstadoPedido
  /** Nombre de quien hizo el cambio. */
  usuario: string
  /** Fecha y hora ISO. */
  fecha: string
  motivo: string
}

/** Un producto cuya cantidad cambió en una modificación. Nuevo: `antes` 0; quitado: `despues` 0. */
export interface CambioDeCantidad {
  producto: number
  nombre: string
  antes: number
  despues: number
}

/** Una modificación de los ítems (HU-12): quién, cuándo, totales y qué cambió. */
export interface ModificacionPedido {
  /** Fecha y hora ISO. */
  fecha: string
  /** Nombre de quien lo modificó. */
  usuario: string
  total_anterior: string
  total_nuevo: string
  cambios: CambioDeCantidad[]
}

/** Detalle de un pedido (GET /pedidos/{id}/ y respuesta de POST /pedidos/). */
export interface Pedido {
  id: number
  numero: string
  cliente: number
  comercio: string
  /** Zona copiada en el pedido. */
  zona: string
  /** Mínimo de esa zona: el que exige la RN-01 al modificar. Decimal con punto. */
  monto_minimo: string
  /** YYYY-MM-DD */
  fecha_entrega: string
  /** Hasta cuándo se puede modificar o cancelar (RN-03), ISO con zona horaria. */
  corte: string
  /** CONFIRMADO y antes del corte. */
  puede_modificar: boolean
  /**
   * Si quien lo mira lo puede cancelar: antes del corte, los tres roles; pasado el corte o
   * en preparación, solo ADMIN y con motivo (RN-11).
   */
  puede_cancelar: boolean
  estado: EstadoPedido
  /** Calculado por el servidor (RN-08). */
  total: string
  observaciones: string
  items: ItemPedido[]
  historial: CambioDeEstado[]
  /** De la más vieja a la más nueva. */
  modificaciones: ModificacionPedido[]
}

/**
 * Quién mira el pedido, para elegir los textos: el comercio ("tu pedido", "podés") o la
 * distribuidora que lo carga o lo gestiona a nombre de un cliente ("el pedido", "se puede").
 */
export type Perspectiva = 'cliente' | 'distribuidora'

/** Lo que se manda para confirmar un pedido. Precios y totales no se mandan (RN-08). */
export interface NuevoPedido {
  /** Comercio del pedido: obligatorio para ADMIN y OPERADOR (HU-11); el CLIENTE no lo manda. */
  cliente?: number
  items: { producto: number; cantidad: number }[]
  observaciones?: string
}

/** GET /pedidos/proxima-entrega/: a qué entrega iría un pedido confirmado ahora. */
export interface ProximaEntrega {
  /** YYYY-MM-DD */
  fecha_entrega: string
  /** ISO con zona horaria. */
  corte: string
  zona: string
  /** Mínimo de la zona (RN-01), decimal con punto. */
  monto_minimo: string
  /** El pedido no cancelado que ya tiene para esa fecha (RN-04), o null. */
  pedido_existente: { id: number; numero: string } | null
}

/** Un renglón del listado (GET /pedidos/). */
export interface PedidoResumen {
  id: number
  numero: string
  cliente: number
  comercio: string
  /** Nombre de la zona copiada en el pedido al confirmarlo. */
  zona: string
  /** YYYY-MM-DD */
  fecha_entrega: string
  estado: EstadoPedido
  total: string
  /** Cantidad de productos distintos. */
  cantidad_items: number
}

/** Un comercio activo que todavía no pidió para la fecha del panel (para llamarlo). */
export interface ClienteSinPedido {
  id: number
  nombre_fantasia: string
  razon_social: string
  telefono: string
  zona: string
}

/** GET /pedidos/panel/: indicadores de una fecha de entrega (HU-15). */
export interface Panel {
  /** YYYY-MM-DD: la pedida o, si no se mandó, el próximo reparto. */
  fecha: string
  zona: number | null
  estado: EstadoPedido | null
  /** Cantidad, monto y bultos no cuentan cancelados ni no entregados. */
  cantidad_pedidos: number
  monto_total: string
  bultos: number
  /** Todos los estados, sin aplicar el filtro de estado. */
  por_estado: Record<EstadoPedido, number>
  clientes_sin_pedido: ClienteSinPedido[]
}

/** Un pedido que no puede pasar al estado pedido (409 RN-10 del cambio masivo). */
export interface PedidoQueNoPuedeCambiar {
  id: number
  numero: string
  estado_actual: EstadoPedido
  permitidos: EstadoPedido[]
}

/** Un producto a armar: la suma de sus bultos en los pedidos de la hoja (RN-13). */
export interface FilaConsolidado {
  producto: number
  codigo: string
  nombre: string
  presentacion: string
  categoria: string
  bultos: number
}

/** La hoja de una zona para imprimir. Filas ordenadas por categoría y nombre. */
export interface HojaConsolidado {
  zona: { id: number; nombre: string }
  cantidad_pedidos: number
  total_bultos: number
  filas: FilaConsolidado[]
}

/**
 * GET /pedidos/consolidado/ (HU-16): pedidos CONFIRMADO y EN_PREPARACION de una fecha.
 * Con zona, una sola hoja aunque esté vacía; sin zona, una por zona con pedidos.
 */
export interface Consolidado {
  /** YYYY-MM-DD: la pedida o, si no se mandó, el próximo reparto. */
  fecha: string
  zona: number | null
  cantidad_pedidos: number
  total_bultos: number
  zonas: HojaConsolidado[]
}
