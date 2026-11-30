import { useState } from 'react'

import { DialogoConfirmacion } from '../../components/ui/DialogoConfirmacion'
import { traducirError } from '../../lib/errores'
import type { Categoria, Producto } from '../../types/catalogo'
import { useCambiarEstadoCategoria, useCambiarEstadoProducto } from './queries'

/*
 * Confirmaciones para activar o desactivar (baja lógica, RN-09). Los 409 se muestran con
 * el detalle del backend, que dice el motivo y qué hacer ("tiene N producto(s)
 * activo(s)...", "su categoría X está inactiva...").
 */

function Nombre({ children }: { children: string }) {
  return <strong className="font-medium text-slate-900">{children}</strong>
}

export function ConfirmarEstadoProducto({
  producto,
  onCerrar,
}: {
  producto: Producto
  onCerrar: () => void
}) {
  const cambiar = useCambiarEstadoProducto()
  const [error, setError] = useState<string | null>(null)
  const desactivar = producto.activo

  function confirmar() {
    setError(null)
    cambiar.mutate(
      { id: producto.id, activar: !desactivar },
      { onSuccess: onCerrar, onError: (e) => setError(traducirError(e).mensaje) },
    )
  }

  return (
    <DialogoConfirmacion
      titulo={desactivar ? 'Desactivar producto' : 'Activar producto'}
      textoConfirmar={desactivar ? 'Desactivar' : 'Activar'}
      variante={desactivar ? 'peligro' : 'primario'}
      pendiente={cambiar.isPending}
      error={error}
      onConfirmar={confirmar}
      onCerrar={onCerrar}
    >
      {desactivar ? (
        <p>
          <Nombre>{producto.nombre}</Nombre> sale del catálogo y no se va a poder pedir. Los pedidos
          que ya lo tienen no cambian. El producto no se borra y lo podés volver a activar.
        </p>
      ) : (
        <p>
          <Nombre>{producto.nombre}</Nombre> vuelve al catálogo. Su categoría (
          {producto.categoria.nombre}) tiene que estar activa.
        </p>
      )}
    </DialogoConfirmacion>
  )
}

export function ConfirmarEstadoCategoria({
  categoria,
  onCerrar,
}: {
  categoria: Categoria
  onCerrar: () => void
}) {
  const cambiar = useCambiarEstadoCategoria()
  const [error, setError] = useState<string | null>(null)
  const desactivar = categoria.activo

  function confirmar() {
    setError(null)
    cambiar.mutate(
      { id: categoria.id, activar: !desactivar },
      { onSuccess: onCerrar, onError: (e) => setError(traducirError(e).mensaje) },
    )
  }

  return (
    <DialogoConfirmacion
      titulo={desactivar ? 'Desactivar categoría' : 'Activar categoría'}
      textoConfirmar={desactivar ? 'Desactivar' : 'Activar'}
      variante={desactivar ? 'peligro' : 'primario'}
      pendiente={cambiar.isPending}
      error={error}
      onConfirmar={confirmar}
      onCerrar={onCerrar}
    >
      {desactivar ? (
        <p>
          <Nombre>{categoria.nombre}</Nombre> no se va a poder asignar a productos. Solo se puede
          desactivar si no tiene productos activos. La categoría no se borra y la podés volver a
          activar.
        </p>
      ) : (
        <p>
          <Nombre>{categoria.nombre}</Nombre> se va a poder asignar a productos de nuevo.
        </p>
      )}
    </DialogoConfirmacion>
  )
}
