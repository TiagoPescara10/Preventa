import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { type FieldValues, type Path, useForm, type UseFormSetError } from 'react-hook-form'

import { Button } from '../../components/ui/Button'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import { Spinner } from '../../components/ui/Spinner'
import { MENSAJES, traducirError } from '../../lib/errores'
import { ETIQUETA_ROL, ROLES } from '../../lib/roles'
import {
  type UsuarioCrearForm,
  usuarioCrearSchema,
  type UsuarioEditarForm,
  usuarioEditarSchema,
} from '../../lib/schemas'
import type { Rol, UsuarioAdmin } from '../../types/usuario'
import { mensajeParaUsuario } from './mensajes'
import { useCrearUsuario, useEditarUsuario } from './queries'

/**
 * Pasa los errores por campo de un 400 a React Hook Form y devuelve el mensaje
 * general (non_field_errors, regla RN, red...) para mostrar debajo del formulario.
 */
function aplicarErrorDelBackend<T extends FieldValues>(
  error: unknown,
  campos: readonly Path<T>[],
  setError: UseFormSetError<T>,
): string | null {
  const traducido = traducirError(error)
  const otrosErrores: string[] = []
  for (const [campo, mensajes] of Object.entries(traducido.campos ?? {})) {
    if ((campos as readonly string[]).includes(campo)) {
      setError(campo as Path<T>, { message: mensajes.join(' ') })
    } else {
      otrosErrores.push(...mensajes)
    }
  }
  if (otrosErrores.length) return otrosErrores.join(' ')
  // Si todos los errores quedaron debajo de su campo, no hace falta un mensaje general.
  if (traducido.campos && traducido.mensaje === MENSAJES.datosInvalidos) return null
  return mensajeParaUsuario(traducido)
}

function ErrorGeneral({ mensaje }: { mensaje: string | null }) {
  if (!mensaje) return null
  return (
    <p
      role="alert"
      className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800 ring-1 ring-red-200"
    >
      {mensaje}
    </p>
  )
}

function Acciones({
  enviando,
  onCancelar,
  texto,
}: {
  enviando: boolean
  onCancelar: () => void
  texto: string
}) {
  return (
    <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
      <Button variante="secundario" onClick={onCancelar} disabled={enviando}>
        Cancelar
      </Button>
      <Button type="submit" disabled={enviando} className="flex items-center justify-center gap-2">
        {enviando && <Spinner />}
        {enviando ? 'Guardando…' : texto}
      </Button>
    </div>
  )
}

function SelectRol({
  props,
  registro,
  conVacio,
}: {
  props: object
  registro: object
  conVacio: boolean
}) {
  return (
    <select className={estiloControl} {...props} {...registro}>
      {conVacio && <option value="">Elegí un rol</option>}
      {ROLES.map((rol) => (
        <option key={rol} value={rol}>
          {ETIQUETA_ROL[rol]}
        </option>
      ))}
    </select>
  )
}

export function ModalCrearUsuario({ onCerrar }: { onCerrar: () => void }) {
  const crear = useCrearUsuario()
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<UsuarioCrearForm>({
    resolver: zodResolver(usuarioCrearSchema),
    defaultValues: { email: '', nombre: '', rol: '' as Rol, password: '' },
  })

  const onSubmit = handleSubmit((datos) => {
    setErrorGeneral(null)
    crear.mutate(datos, {
      onSuccess: onCerrar,
      onError: (error) =>
        setErrorGeneral(
          aplicarErrorDelBackend(error, ['email', 'nombre', 'rol', 'password'], setError),
        ),
    })
  })

  return (
    <Modal titulo="Nuevo usuario" onCerrar={onCerrar} bloqueado={crear.isPending}>
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={crear.isPending}>
        <Campo id="usuario-email" label="Email" error={errors.email?.message}>
          {(props) => (
            <input
              type="email"
              autoComplete="off"
              className={estiloControl}
              {...props}
              {...register('email')}
            />
          )}
        </Campo>
        <Campo id="usuario-nombre" label="Nombre" error={errors.nombre?.message}>
          {(props) => (
            <input type="text" className={estiloControl} {...props} {...register('nombre')} />
          )}
        </Campo>
        <Campo id="usuario-rol" label="Rol" error={errors.rol?.message}>
          {(props) => <SelectRol props={props} registro={register('rol')} conVacio />}
        </Campo>
        <Campo
          id="usuario-password"
          label="Contraseña inicial"
          error={errors.password?.message}
          ayuda="Mínimo 8 caracteres. No puede ser muy común, solo números ni parecida al email."
        >
          {(props) => (
            <input
              type="password"
              autoComplete="new-password"
              className={estiloControl}
              {...props}
              {...register('password')}
            />
          )}
        </Campo>
        <ErrorGeneral mensaje={errorGeneral} />
        <Acciones enviando={crear.isPending} onCancelar={onCerrar} texto="Crear usuario" />
      </form>
    </Modal>
  )
}

export function ModalEditarUsuario({
  usuario,
  onCerrar,
}: {
  usuario: UsuarioAdmin
  onCerrar: () => void
}) {
  const editar = useEditarUsuario()
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<UsuarioEditarForm>({
    resolver: zodResolver(usuarioEditarSchema),
    defaultValues: { nombre: usuario.nombre, rol: usuario.rol },
  })

  const onSubmit = handleSubmit((datos) => {
    setErrorGeneral(null)
    editar.mutate(
      { id: usuario.id, datos },
      {
        onSuccess: onCerrar,
        onError: (error) =>
          setErrorGeneral(aplicarErrorDelBackend(error, ['nombre', 'rol'], setError)),
      },
    )
  })

  return (
    <Modal titulo="Editar usuario" onCerrar={onCerrar} bloqueado={editar.isPending}>
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={editar.isPending}>
        <Campo id="usuario-email" label="Email" ayuda="El email no se puede modificar.">
          {(props) => (
            <input
              type="email"
              className={estiloControl}
              value={usuario.email}
              disabled
              {...props}
            />
          )}
        </Campo>
        <Campo id="usuario-nombre" label="Nombre" error={errors.nombre?.message}>
          {(props) => (
            <input type="text" className={estiloControl} {...props} {...register('nombre')} />
          )}
        </Campo>
        <Campo id="usuario-rol" label="Rol" error={errors.rol?.message}>
          {(props) => <SelectRol props={props} registro={register('rol')} conVacio={false} />}
        </Campo>
        <ErrorGeneral mensaje={errorGeneral} />
        <Acciones enviando={editar.isPending} onCancelar={onCerrar} texto="Guardar cambios" />
      </form>
    </Modal>
  )
}
