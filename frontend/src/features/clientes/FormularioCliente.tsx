import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'

import type { DatosCliente } from '../../api/clientes'
import { AccionesFormulario } from '../../components/ui/AccionesFormulario'
import { AlertaError } from '../../components/ui/AlertaError'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import { normalizarCuit } from '../../lib/cuit'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { type ClienteForm, clienteSchema } from '../../lib/schemas'
import type { Cliente } from '../../types/cliente'
import { useZonas } from '../zonas/queries'
import { useCrearCliente, useEditarCliente } from './queries'

const CAMPOS = [
  'razon_social',
  'nombre_fantasia',
  'cuit',
  'direccion',
  'localidad',
  'telefono',
  'zona',
] as const

const VACIO: ClienteForm = {
  razon_social: '',
  nombre_fantasia: '',
  cuit: '',
  direccion: '',
  localidad: '',
  telefono: '',
  zona: '',
}

/** Lo que espera el backend: CUIT normalizado y la zona como número. */
function aDatosCliente(form: ClienteForm): DatosCliente {
  return { ...form, cuit: normalizarCuit(form.cuit), zona: Number(form.zona) }
}

/**
 * Selector de zona: solo zonas activas (RN-09), más la actual si se edita y ya no lo está.
 * Es controlado para que muestre la zona elegida aunque las opciones lleguen después.
 */
function SelectZona({
  props,
  campo,
  actual,
}: {
  props: object
  campo: { value: string; onChange: (valor: string) => void; onBlur: () => void }
  actual?: Cliente['zona']
}) {
  const zonas = useZonas({ activo: true })
  const activas = zonas.data ?? []
  const incluirActual = actual && !activas.some((z) => z.id === actual.id)
  return (
    <select
      className={estiloControl}
      {...props}
      value={campo.value}
      onChange={(e) => campo.onChange(e.target.value)}
      onBlur={campo.onBlur}
    >
      <option value="">
        {zonas.isPending
          ? 'Cargando zonas…'
          : zonas.isError
            ? 'No se pudieron cargar las zonas'
            : activas.length === 0 && !incluirActual
              ? 'No hay zonas activas: creá una en Zonas'
              : 'Elegí una zona'}
      </option>
      {incluirActual && <option value={String(actual.id)}>{actual.nombre} (inactiva)</option>}
      {activas.map((z) => (
        <option key={z.id} value={String(z.id)}>
          {z.nombre}
        </option>
      ))}
    </select>
  )
}

/** Modal de alta (sin `cliente`) o edición (con `cliente`) de un comercio. Solo ADMIN. */
export function ModalCliente({ cliente, onCerrar }: { cliente?: Cliente; onCerrar: () => void }) {
  const crear = useCrearCliente()
  const editar = useEditarCliente()
  const enviando = crear.isPending || editar.isPending
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ClienteForm>({
    resolver: zodResolver(clienteSchema),
    defaultValues: cliente
      ? {
          razon_social: cliente.razon_social,
          nombre_fantasia: cliente.nombre_fantasia,
          cuit: cliente.cuit,
          direccion: cliente.direccion,
          localidad: cliente.localidad,
          telefono: cliente.telefono,
          zona: String(cliente.zona.id),
        }
      : VACIO,
  })

  const onSubmit = handleSubmit((form) => {
    setErrorGeneral(null)
    const opciones = {
      onSuccess: onCerrar,
      onError: (error: unknown) => setErrorGeneral(aplicarErrorDelBackend(error, CAMPOS, setError)),
    }
    const datos = aDatosCliente(form)
    if (cliente) editar.mutate({ id: cliente.id, datos }, opciones)
    else crear.mutate(datos, opciones)
  })

  function texto(campo: (typeof CAMPOS)[number], label: string, extra: object = {}) {
    return (
      <Campo id={`cliente-${campo}`} label={label} error={errors[campo]?.message}>
        {(props) => (
          <input type="text" className={estiloControl} {...extra} {...props} {...register(campo)} />
        )}
      </Campo>
    )
  }

  return (
    <Modal
      titulo={cliente ? 'Editar cliente' : 'Nuevo cliente'}
      onCerrar={onCerrar}
      bloqueado={enviando}
    >
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={enviando}>
        {texto('nombre_fantasia', 'Nombre de fantasía', { placeholder: 'Almacén Doña Rosa' })}
        {texto('razon_social', 'Razón social', { placeholder: 'Rosa Gómez S.R.L.' })}
        <Campo
          id="cliente-cuit"
          label="CUIT"
          error={errors.cuit?.message}
          ayuda="11 dígitos, con o sin guiones."
        >
          {(props) => (
            <input
              type="text"
              inputMode="numeric"
              placeholder="30-71234567-1"
              className={estiloControl}
              {...props}
              {...register('cuit')}
            />
          )}
        </Campo>
        <div className="grid gap-4 sm:grid-cols-2">
          {texto('direccion', 'Dirección', { autoComplete: 'street-address' })}
          {texto('localidad', 'Localidad')}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          {texto('telefono', 'Teléfono', { inputMode: 'tel', autoComplete: 'tel' })}
          <Controller
            control={control}
            name="zona"
            render={({ field }) => (
              <Campo id="cliente-zona" label="Zona" error={errors.zona?.message}>
                {(props) => <SelectZona props={props} campo={field} actual={cliente?.zona} />}
              </Campo>
            )}
          />
        </div>
        <AlertaError mensaje={errorGeneral} />
        <AccionesFormulario
          enviando={enviando}
          onCancelar={onCerrar}
          texto={cliente ? 'Guardar cambios' : 'Crear cliente'}
        />
      </form>
    </Modal>
  )
}
