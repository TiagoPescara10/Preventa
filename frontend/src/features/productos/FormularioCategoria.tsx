import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'

import { AccionesFormulario } from '../../components/ui/AccionesFormulario'
import { AlertaError } from '../../components/ui/AlertaError'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { type CategoriaForm, categoriaSchema } from '../../lib/schemas'
import type { Categoria } from '../../types/catalogo'
import { useCrearCategoria, useEditarCategoria } from './queries'

/** Modal de alta (sin `categoria`) o edición (con `categoria`). Solo ADMIN. */
export function ModalCategoria({
  categoria,
  onCerrar,
}: {
  categoria?: Categoria
  onCerrar: () => void
}) {
  const crear = useCrearCategoria()
  const editar = useEditarCategoria()
  const enviando = crear.isPending || editar.isPending
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<CategoriaForm>({
    resolver: zodResolver(categoriaSchema),
    defaultValues: { nombre: categoria?.nombre ?? '' },
  })

  const onSubmit = handleSubmit((datos) => {
    setErrorGeneral(null)
    const opciones = {
      onSuccess: onCerrar,
      onError: (error: unknown) =>
        setErrorGeneral(aplicarErrorDelBackend(error, ['nombre'], setError)),
    }
    if (categoria) editar.mutate({ id: categoria.id, datos }, opciones)
    else crear.mutate(datos, opciones)
  })

  return (
    <Modal
      titulo={categoria ? 'Editar categoría' : 'Nueva categoría'}
      onCerrar={onCerrar}
      bloqueado={enviando}
    >
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={enviando}>
        <Campo id="categoria-nombre" label="Nombre" error={errors.nombre?.message}>
          {(props) => (
            <input
              type="text"
              placeholder="Bebidas"
              className={estiloControl}
              {...props}
              {...register('nombre')}
            />
          )}
        </Campo>
        <AlertaError mensaje={errorGeneral} />
        <AccionesFormulario
          enviando={enviando}
          onCancelar={onCerrar}
          texto={categoria ? 'Guardar cambios' : 'Crear categoría'}
        />
      </form>
    </Modal>
  )
}
