import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { Controller, useForm, useWatch } from 'react-hook-form'

import { AccionesFormulario } from '../../components/ui/AccionesFormulario'
import { AlertaError } from '../../components/ui/AlertaError'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { SelectorComercio } from '../clientes/SelectorComercio'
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

/** Lo que espera el backend: `cliente` es el id del comercio solo si el rol es CLIENTE. */
function idComercio(rol: string, cliente: string): number | null {
  return rol === 'CLIENTE' && cliente ? Number(cliente) : null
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
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<UsuarioCrearForm>({
    resolver: zodResolver(usuarioCrearSchema),
    defaultValues: { email: '', nombre: '', rol: '' as Rol, cliente: '', password: '' },
  })
  // El selector de comercio solo aparece para el rol Cliente.
  const rol = useWatch({ control, name: 'rol' })

  const onSubmit = handleSubmit(({ cliente, ...datos }) => {
    setErrorGeneral(null)
    crear.mutate(
      { ...datos, cliente: idComercio(datos.rol, cliente) },
      {
        onSuccess: onCerrar,
        onError: (error) =>
          setErrorGeneral(
            aplicarErrorDelBackend(
              error,
              ['email', 'nombre', 'rol', 'cliente', 'password'],
              setError,
              mensajeParaUsuario,
            ),
          ),
      },
    )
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
        {rol === 'CLIENTE' && (
          <Controller
            control={control}
            name="cliente"
            render={({ field }) => (
              <SelectorComercio
                id="usuario-cliente"
                valor={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                error={errors.cliente?.message}
              />
            )}
          />
        )}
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
        <AlertaError mensaje={errorGeneral} />
        <AccionesFormulario
          enviando={crear.isPending}
          onCancelar={onCerrar}
          texto="Crear usuario"
        />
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
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<UsuarioEditarForm>({
    resolver: zodResolver(usuarioEditarSchema),
    defaultValues: {
      nombre: usuario.nombre,
      rol: usuario.rol,
      cliente: usuario.cliente ? String(usuario.cliente.id) : '',
    },
  })
  const rol = useWatch({ control, name: 'rol' })

  const onSubmit = handleSubmit(({ cliente, ...datos }) => {
    setErrorGeneral(null)
    editar.mutate(
      { id: usuario.id, datos: { ...datos, cliente: idComercio(datos.rol, cliente) } },
      {
        onSuccess: onCerrar,
        onError: (error) =>
          setErrorGeneral(
            aplicarErrorDelBackend(
              error,
              ['nombre', 'rol', 'cliente'],
              setError,
              mensajeParaUsuario,
            ),
          ),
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
        {rol === 'CLIENTE' && (
          <Controller
            control={control}
            name="cliente"
            render={({ field }) => (
              <SelectorComercio
                id="usuario-cliente"
                valor={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                error={errors.cliente?.message}
                actual={usuario.cliente}
              />
            )}
          />
        )}
        <AlertaError mensaje={errorGeneral} />
        <AccionesFormulario
          enviando={editar.isPending}
          onCancelar={onCerrar}
          texto="Guardar cambios"
        />
      </form>
    </Modal>
  )
}
