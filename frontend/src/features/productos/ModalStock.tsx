import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'

import { AccionesFormulario } from '../../components/ui/AccionesFormulario'
import { AlertaError } from '../../components/ui/AlertaError'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { type StockForm, stockSchema } from '../../lib/schemas'
import type { Producto } from '../../types/catalogo'
import { useActualizarStock } from './queries'

/** "Actualizar stock" (ADMIN y OPERADOR): fija el stock disponible, un entero >= 0. */
export function ModalStock({ producto, onCerrar }: { producto: Producto; onCerrar: () => void }) {
  const actualizar = useActualizarStock()
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<StockForm>({
    resolver: zodResolver(stockSchema),
    defaultValues: { stock_disponible: String(producto.stock_disponible) },
  })

  const onSubmit = handleSubmit((form) => {
    setErrorGeneral(null)
    actualizar.mutate(
      { id: producto.id, stock: Number(form.stock_disponible) },
      {
        onSuccess: onCerrar,
        onError: (error) =>
          setErrorGeneral(aplicarErrorDelBackend(error, ['stock_disponible'], setError)),
      },
    )
  })

  return (
    <Modal titulo="Actualizar stock" onCerrar={onCerrar} bloqueado={actualizar.isPending}>
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={actualizar.isPending}>
        <p className="text-sm text-slate-700">
          <strong className="font-medium text-slate-900">{producto.nombre}</strong> ·{' '}
          {producto.presentacion} · código {producto.codigo}
        </p>
        <Campo
          id="stock-disponible"
          label="Stock disponible (bultos)"
          error={errors.stock_disponible?.message}
          ayuda={`Número entero, 0 o más. Ahora: ${producto.stock_disponible}.`}
        >
          {(props) => (
            <input
              type="text"
              inputMode="numeric"
              autoComplete="off"
              className={estiloControl}
              {...props}
              {...register('stock_disponible')}
            />
          )}
        </Campo>
        <AlertaError mensaje={errorGeneral} />
        <AccionesFormulario
          enviando={actualizar.isPending}
          onCancelar={onCerrar}
          texto="Guardar stock"
        />
      </form>
    </Modal>
  )
}
