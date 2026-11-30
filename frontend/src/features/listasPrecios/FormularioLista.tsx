import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'

import { AccionesFormulario } from '../../components/ui/AccionesFormulario'
import { AlertaError } from '../../components/ui/AlertaError'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { type ListaForm, listaSchema } from '../../lib/schemas'
import type { ListaPrecios } from '../../types/catalogo'
import { useCrearLista, useEditarLista } from './queries'

/** Modal de alta (sin `lista`) o edición del nombre (con `lista`). */
export function ModalLista({ lista, onCerrar }: { lista?: ListaPrecios; onCerrar: () => void }) {
  const crear = useCrearLista()
  const editar = useEditarLista()
  const enviando = crear.isPending || editar.isPending
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ListaForm>({
    resolver: zodResolver(listaSchema),
    defaultValues: { nombre: lista?.nombre ?? '' },
  })

  const onSubmit = handleSubmit((datos) => {
    setErrorGeneral(null)
    const opciones = {
      onSuccess: onCerrar,
      onError: (error: unknown) =>
        setErrorGeneral(aplicarErrorDelBackend(error, ['nombre'], setError)),
    }
    if (lista) editar.mutate({ id: lista.id, datos }, opciones)
    else crear.mutate(datos, opciones)
  })

  return (
    <Modal
      titulo={lista ? 'Editar lista de precios' : 'Nueva lista de precios'}
      onCerrar={onCerrar}
      bloqueado={enviando}
    >
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={enviando}>
        <Campo id="lista-nombre" label="Nombre" error={errors.nombre?.message}>
          {(props) => (
            <input
              type="text"
              placeholder="Minorista"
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
          texto={lista ? 'Guardar cambios' : 'Crear lista'}
        />
      </form>
    </Modal>
  )
}
