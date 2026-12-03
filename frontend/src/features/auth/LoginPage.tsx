import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { type Location, Navigate, useLocation } from 'react-router'

import { Button } from '../../components/ui/Button'
import { PantallaCarga } from '../../components/ui/PantallaCarga'
import { Spinner } from '../../components/ui/Spinner'
import { useAuth } from '../../hooks/useAuth'
import { MENSAJES, traducirError } from '../../lib/errores'
import { type LoginForm, loginSchema } from '../../lib/schemas'
import { inicioPorRol } from '../../routes/navegacion'

/** Ruta que el usuario intentaba abrir antes de que lo mandaran al login. */
function rutaDeOrigen(state: unknown): string | null {
  const desde = (state as { desde?: Location } | null)?.desde
  if (!desde || desde.pathname === '/login') return null
  return `${desde.pathname}${desde.search}${desde.hash}`
}

function mensajeDeError(error: unknown): string {
  const { status, mensaje } = traducirError(error)
  return status === 401 ? MENSAJES.credenciales : mensaje
}

const estiloInput =
  'block min-h-11 w-full rounded-md border border-slate-300 px-3 py-2 text-base shadow-sm ' +
  'sm:min-h-0 ' +
  'focus:border-slate-900 focus:ring-2 focus:ring-slate-900/20 focus:outline-none ' +
  'aria-invalid:border-red-600 aria-invalid:focus:ring-red-600/20'

export function LoginPage() {
  const { usuario, cargando, login } = useAuth()
  const location = useLocation()

  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) })

  const mutacion = useMutation({
    mutationFn: ({ email, password }: LoginForm) => login(email, password),
    // El error se muestra debajo del formulario, no como toast.
    meta: { silenciarError: true },
    onError: (error) => {
      const { campos } = traducirError(error)
      for (const campo of ['email', 'password'] as const) {
        const mensajes = campos?.[campo]
        if (mensajes?.length) setError(campo, { message: mensajes[0] })
      }
    },
  })

  if (cargando) return <PantallaCarga />
  if (usuario) {
    return <Navigate to={rutaDeOrigen(location.state) ?? inicioPorRol(usuario.rol)} replace />
  }

  const enviando = mutacion.isPending
  const onSubmit = handleSubmit((datos) => mutacion.mutate(datos))

  return (
    <main className="flex min-h-dvh items-start justify-center bg-slate-50 px-4 py-10 sm:items-center">
      <section
        aria-labelledby="titulo-login"
        className="w-full max-w-sm rounded-lg bg-white p-6 shadow-sm ring-1 ring-slate-200 sm:p-8"
      >
        <h1 id="titulo-login" className="text-2xl font-semibold text-slate-900">
          Iniciar sesión
        </h1>
        <p className="mt-1 text-sm text-slate-600">Ingresá con tu email y contraseña.</p>

        <form noValidate onSubmit={onSubmit} className="mt-6 space-y-4" aria-busy={enviando}>
          <div>
            <label htmlFor="email" className="mb-1 block text-sm font-medium text-slate-800">
              Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              inputMode="email"
              aria-invalid={errors.email ? true : undefined}
              aria-describedby={errors.email ? 'email-error' : undefined}
              className={estiloInput}
              {...register('email')}
            />
            {errors.email && (
              <p id="email-error" className="mt-1 text-sm text-red-700">
                {errors.email.message}
              </p>
            )}
          </div>

          <div>
            <label htmlFor="password" className="mb-1 block text-sm font-medium text-slate-800">
              Contraseña
            </label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              aria-invalid={errors.password ? true : undefined}
              aria-describedby={errors.password ? 'password-error' : undefined}
              className={estiloInput}
              {...register('password')}
            />
            {errors.password && (
              <p id="password-error" className="mt-1 text-sm text-red-700">
                {errors.password.message}
              </p>
            )}
          </div>

          <Button
            type="submit"
            disabled={enviando}
            className="flex w-full items-center justify-center gap-2 py-2.5"
          >
            {enviando && <Spinner />}
            {enviando ? 'Ingresando…' : 'Ingresar'}
          </Button>

          {mutacion.isError && (
            <p
              role="alert"
              className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800 ring-1 ring-red-200"
            >
              {mensajeDeError(mutacion.error)}
            </p>
          )}
        </form>
      </section>
    </main>
  )
}
