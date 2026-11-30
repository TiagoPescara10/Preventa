import { useState } from 'react'

import { type Pestana, Pestanas } from '../../components/ui/Pestanas'
import { useAuth } from '../../hooks/useAuth'
import { ListaCategorias } from './ListaCategorias'
import { ListaProductos } from './ListaProductos'

type IdPestana = 'productos' | 'categorias'

const PESTANAS: readonly Pestana<IdPestana>[] = [
  { id: 'productos', titulo: 'Productos' },
  { id: 'categorias', titulo: 'Categorías' },
]

/**
 * Productos y categorías (HU-06). ADMIN ve las dos pestañas y hace el ABM. OPERADOR solo
 * ve los productos y actualiza el stock: no tiene la pestaña de categorías.
 */
export function ProductosPage() {
  const { usuario } = useAuth()
  const esAdmin = usuario?.rol === 'ADMIN'
  const [pestana, setPestana] = useState<IdPestana>('productos')

  return (
    <section className="space-y-4 p-4 sm:p-6">
      <h1 className="text-2xl font-semibold text-slate-900">Productos</h1>
      {esAdmin ? (
        <Pestanas
          etiqueta="Productos y categorías"
          pestanas={PESTANAS}
          activa={pestana}
          onCambiar={setPestana}
        >
          {pestana === 'productos' ? <ListaProductos puedeEditar /> : <ListaCategorias />}
        </Pestanas>
      ) : (
        <ListaProductos puedeEditar={false} />
      )}
    </section>
  )
}
