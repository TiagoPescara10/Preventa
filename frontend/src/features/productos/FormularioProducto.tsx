import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'

import type { DatosProducto } from '../../api/productos'
import { AccionesFormulario } from '../../components/ui/AccionesFormulario'
import { AlertaError } from '../../components/ui/AlertaError'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { type ProductoForm, productoSchema } from '../../lib/schemas'
import type { Producto } from '../../types/catalogo'
import { useCategorias, useCrearProducto, useEditarProducto } from './queries'

const CAMPOS = ['codigo', 'nombre', 'presentacion', 'categoria', 'stock_disponible'] as const

const VACIO: ProductoForm = {
  codigo: '',
  nombre: '',
  presentacion: '',
  categoria: '',
  stock_disponible: '0',
}

function aDatosProducto(form: ProductoForm): DatosProducto {
  return {
    codigo: form.codigo,
    nombre: form.nombre,
    presentacion: form.presentacion,
    categoria: Number(form.categoria),
  }
}

/**
 * Selector de categoría: solo categorías activas (RN-09), más la actual si se edita y
 * ya no lo está. Es controlado para que muestre la elegida aunque las opciones lleguen
 * después.
 */
function SelectCategoria({
  props,
  campo,
  actual,
}: {
  props: object
  campo: { value: string; onChange: (valor: string) => void; onBlur: () => void }
  actual?: Producto['categoria']
}) {
  const categorias = useCategorias({ activo: true })
  const activas = categorias.data ?? []
  const incluirActual = actual && !activas.some((c) => c.id === actual.id)
  return (
    <select
      className={estiloControl}
      {...props}
      value={campo.value}
      onChange={(e) => campo.onChange(e.target.value)}
      onBlur={campo.onBlur}
    >
      <option value="">
        {categorias.isPending
          ? 'Cargando categorías…'
          : categorias.isError
            ? 'No se pudieron cargar las categorías'
            : activas.length === 0 && !incluirActual
              ? 'No hay categorías activas: creá una en Categorías'
              : 'Elegí una categoría'}
      </option>
      {incluirActual && <option value={String(actual.id)}>{actual.nombre} (inactiva)</option>}
      {activas.map((c) => (
        <option key={c.id} value={String(c.id)}>
          {c.nombre}
        </option>
      ))}
    </select>
  )
}

/**
 * Modal de alta (sin `producto`) o edición (con `producto`). Solo ADMIN. El stock
 * inicial se carga al crear; después se cambia con "Actualizar stock".
 */
export function ModalProducto({
  producto,
  onCerrar,
}: {
  producto?: Producto
  onCerrar: () => void
}) {
  const crear = useCrearProducto()
  const editar = useEditarProducto()
  const enviando = crear.isPending || editar.isPending
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ProductoForm>({
    resolver: zodResolver(productoSchema),
    defaultValues: producto
      ? {
          codigo: producto.codigo,
          nombre: producto.nombre,
          presentacion: producto.presentacion,
          categoria: String(producto.categoria.id),
          // No se muestra ni se envía al editar; solo cumple con el esquema.
          stock_disponible: String(producto.stock_disponible),
        }
      : VACIO,
  })

  const onSubmit = handleSubmit((form) => {
    setErrorGeneral(null)
    const opciones = {
      onSuccess: onCerrar,
      onError: (error: unknown) => setErrorGeneral(aplicarErrorDelBackend(error, CAMPOS, setError)),
    }
    const datos = aDatosProducto(form)
    if (producto) editar.mutate({ id: producto.id, datos }, opciones)
    else crear.mutate({ ...datos, stock_disponible: Number(form.stock_disponible) }, opciones)
  })

  function texto(campo: 'codigo' | 'nombre' | 'presentacion', label: string, extra: object = {}) {
    return (
      <Campo id={`producto-${campo}`} label={label} error={errors[campo]?.message}>
        {(props) => (
          <input type="text" className={estiloControl} {...extra} {...props} {...register(campo)} />
        )}
      </Campo>
    )
  }

  return (
    <Modal
      titulo={producto ? 'Editar producto' : 'Nuevo producto'}
      onCerrar={onCerrar}
      bloqueado={enviando}
    >
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={enviando}>
        {texto('codigo', 'Código', { placeholder: 'GAL-001', autoComplete: 'off' })}
        {texto('nombre', 'Nombre', { placeholder: 'Galletitas de agua' })}
        {texto('presentacion', 'Presentación', { placeholder: 'Bulto x20' })}
        <Controller
          control={control}
          name="categoria"
          render={({ field }) => (
            <Campo id="producto-categoria" label="Categoría" error={errors.categoria?.message}>
              {(props) => (
                <SelectCategoria props={props} campo={field} actual={producto?.categoria} />
              )}
            </Campo>
          )}
        />
        {!producto && (
          <Campo
            id="producto-stock"
            label="Stock inicial (bultos)"
            error={errors.stock_disponible?.message}
            ayuda="Número entero, 0 o más. Después se cambia con «Actualizar stock»."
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
        )}
        <AlertaError mensaje={errorGeneral} />
        <AccionesFormulario
          enviando={enviando}
          onCancelar={onCerrar}
          texto={producto ? 'Guardar cambios' : 'Crear producto'}
        />
      </form>
    </Modal>
  )
}
