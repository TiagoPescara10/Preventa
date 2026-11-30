import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'

import type { DatosCliente } from '../../api/clientes'
import { AccionesFormulario } from '../../components/ui/AccionesFormulario'
import { AlertaError } from '../../components/ui/AlertaError'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { SelectActivas } from '../../components/ui/SelectActivas'
import { Modal } from '../../components/ui/Modal'
import { normalizarCuit } from '../../lib/cuit'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { type ClienteForm, clienteSchema } from '../../lib/schemas'
import type { Cliente } from '../../types/cliente'
import { useListasPrecios } from '../listasPrecios/queries'
import { useZonas } from '../zonas/queries'
import { useCrearCliente, useEditarCliente } from './queries'

interface PropsSelect {
  props: object
  campo: { value: string; onChange: (valor: string) => void; onBlur: () => void }
}

const CAMPOS = [
  'razon_social',
  'nombre_fantasia',
  'cuit',
  'direccion',
  'localidad',
  'telefono',
  'zona',
  'lista_precios',
] as const

const VACIO: ClienteForm = {
  razon_social: '',
  nombre_fantasia: '',
  cuit: '',
  direccion: '',
  localidad: '',
  telefono: '',
  zona: '',
  lista_precios: '',
}

/** Lo que espera el backend: CUIT normalizado, zona y lista como números. */
function aDatosCliente(form: ClienteForm): DatosCliente {
  return {
    ...form,
    cuit: normalizarCuit(form.cuit),
    zona: Number(form.zona),
    lista_precios: Number(form.lista_precios),
  }
}

/** Zona: solo activas (RN-09), más la actual si se edita y ya no lo está. */
function SelectZona({ props, campo, actual }: PropsSelect & { actual?: Cliente['zona'] }) {
  const zonas = useZonas({ activo: true })
  return (
    <SelectActivas
      props={props}
      campo={campo}
      activas={zonas.data}
      cargando={zonas.isPending}
      conError={zonas.isError}
      actual={actual}
      textos={{
        cargando: 'Cargando zonas…',
        error: 'No se pudieron cargar las zonas',
        vacio: 'No hay zonas activas: creá una en Zonas',
        elegir: 'Elegí una zona',
      }}
    />
  )
}

/** Lista de precios: solo activas (RN-09), más la actual si se edita y ya no lo está. */
function SelectLista({
  props,
  campo,
  actual,
}: PropsSelect & { actual?: Cliente['lista_precios'] }) {
  const listas = useListasPrecios({ activo: true })
  return (
    <SelectActivas
      props={props}
      campo={campo}
      activas={listas.data}
      cargando={listas.isPending}
      conError={listas.isError}
      actual={actual}
      textos={{
        cargando: 'Cargando listas…',
        error: 'No se pudieron cargar las listas',
        vacio: 'No hay listas activas: creá una en Listas de precios',
        elegir: 'Elegí una lista',
      }}
    />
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
          lista_precios: String(cliente.lista_precios.id),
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
        <Controller
          control={control}
          name="lista_precios"
          render={({ field }) => (
            <Campo
              id="cliente-lista_precios"
              label="Lista de precios"
              error={errors.lista_precios?.message}
            >
              {(props) => (
                <SelectLista props={props} campo={field} actual={cliente?.lista_precios} />
              )}
            </Campo>
          )}
        />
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
