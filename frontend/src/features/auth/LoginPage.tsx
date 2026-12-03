import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { type Location, Navigate, useLocation } from 'react-router'

import logoPreventa from '../../assets/marca/preventa-logo.svg'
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
    // Celular y tablet: logo y textos arriba, el formulario abajo. Escritorio (lg): dos
    // columnas, la marca a la izquierda y el formulario a la derecha. En el DOM la marca va
    // primero, así el lector de pantalla y el orden en celular empiezan por qué es Preventa.
    <main className="min-h-dvh bg-slate-50 lg:grid lg:grid-cols-2 lg:grid-rows-[1fr_auto]">
      <header className="px-4 pt-8 text-center sm:pt-12 lg:col-start-1 lg:row-start-1 lg:flex lg:items-center lg:justify-center lg:border-r lg:border-slate-200 lg:bg-white lg:px-12 lg:pt-12">
        <div className="mx-auto max-w-sm lg:max-w-md">
          {/* width y height reservan el lugar mientras carga (sin saltos de diseño). */}
          <img
            src={logoPreventa}
            alt="Preventa"
            width={193}
            height={161}
            className="mx-auto h-auto w-40 sm:w-52 lg:w-72"
          />
          <h1 className="text-marca-marino mt-6 text-xl font-semibold text-balance sm:text-2xl lg:mt-10 lg:text-3xl">
            Los pedidos de tu almacén, directo a la distribuidora
          </h1>
          <p className="mt-2 text-sm text-pretty text-slate-600 sm:text-base lg:mt-4 lg:text-lg">
            Elegí los productos con los precios de tu lista y confirmá el pedido antes del horario
            de corte para recibirlo en el próximo reparto.
          </p>
        </div>
      </header>

      <div className="px-4 py-8 lg:col-start-2 lg:row-span-2 lg:row-start-1 lg:flex lg:items-center lg:justify-center lg:px-12">
        <section
          aria-labelledby="titulo-login"
          className="border-marca-dorado mx-auto w-full max-w-sm rounded-lg border-t-2 bg-white p-6 shadow-sm ring-1 ring-slate-200 sm:p-8"
        >
          <h2 id="titulo-login" className="text-lg font-semibold text-slate-900">
            Iniciar sesión
          </h2>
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
      </div>

      {/* En escritorio queda al pie de la columna de la marca. */}
      <footer className="px-4 pb-8 text-center text-xs text-slate-600 lg:col-start-1 lg:row-start-2 lg:border-r lg:border-slate-200 lg:bg-white lg:pb-10">
        Un producto de <span className="font-semibold">PB DevHouse</span>
      </footer>
    </main>
  )
}
