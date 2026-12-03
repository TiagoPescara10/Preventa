import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { Controller, useForm } from 'react-hook-form'

import { AccionesFormulario } from '../../components/ui/AccionesFormulario'
import { AlertaError } from '../../components/ui/AlertaError'
import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { Modal } from '../../components/ui/Modal'
import type { DatosZona } from '../../api/zonas'
import { DIAS_REPARTO, formatearHora } from '../../lib/dias'
import { aplicarErrorDelBackend } from '../../lib/formularios'
import { type ZonaForm, zonaSchema } from '../../lib/schemas'
import type { DiaSemana, Zona } from '../../types/zona'
import { mensajeParaZona } from './mensajes'
import { useCrearZona, useEditarZona } from './queries'

const CAMPOS = ['nombre', 'dias_reparto', 'hora_corte', 'monto_minimo'] as const

const VACIO: ZonaForm = { nombre: '', dias_reparto: [], hora_corte: '', monto_minimo: '' }

/** Lo que espera el backend: días ordenados y monto con punto decimal. */
function aDatosZona(form: ZonaForm): DatosZona {
  return {
    nombre: form.nombre,
    dias_reparto: [...form.dias_reparto].sort((a, b) => a - b) as DiaSemana[],
    hora_corte: form.hora_corte,
    monto_minimo: form.monto_minimo.replace(',', '.'),
  }
}

/** Casillas de lunes a sábado. Al ser casillas, no se pueden repetir días. */
function CasillasDias({
  valor,
  onChange,
  onBlur,
  error,
}: {
  valor: number[]
  onChange: (dias: number[]) => void
  onBlur: () => void
  error?: string
}) {
  const idError = 'zona-dias-error'
  return (
    <fieldset
      aria-describedby={error ? idError : undefined}
      aria-invalid={error ? true : undefined}
    >
      <legend className="mb-1 block text-sm font-medium text-slate-800">Días de reparto</legend>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        {DIAS_REPARTO.map((dia) => (
          <label
            key={dia.valor}
            className="flex min-h-11 items-center gap-2 rounded-md px-2 py-1.5 text-sm text-slate-800 ring-1 ring-slate-200 has-[:checked]:bg-slate-50 has-[:checked]:ring-slate-400 sm:min-h-0"
          >
            <input
              type="checkbox"
              className="h-4 w-4"
              checked={valor.includes(dia.valor)}
              onBlur={onBlur}
              onChange={(e) =>
                onChange(
                  e.target.checked ? [...valor, dia.valor] : valor.filter((d) => d !== dia.valor),
                )
              }
            />
            {dia.nombre}
          </label>
        ))}
      </div>
      {error && (
        <p id={idError} className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
    </fieldset>
  )
}

/** Modal de alta (sin `zona`) o edición (con `zona`) de una zona de reparto. */
export function ModalZona({ zona, onCerrar }: { zona?: Zona; onCerrar: () => void }) {
  const crear = useCrearZona()
  const editar = useEditarZona()
  const enviando = crear.isPending || editar.isPending
  const [errorGeneral, setErrorGeneral] = useState<string | null>(null)
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<ZonaForm>({
    resolver: zodResolver(zonaSchema),
    defaultValues: zona
      ? {
          nombre: zona.nombre,
          dias_reparto: zona.dias_reparto,
          hora_corte: formatearHora(zona.hora_corte),
          monto_minimo: zona.monto_minimo,
        }
      : VACIO,
  })

  const onSubmit = handleSubmit((form) => {
    setErrorGeneral(null)
    const opciones = {
      onSuccess: onCerrar,
      onError: (error: unknown) =>
        setErrorGeneral(aplicarErrorDelBackend(error, CAMPOS, setError, mensajeParaZona)),
    }
    const datos = aDatosZona(form)
    if (zona) editar.mutate({ id: zona.id, datos }, opciones)
    else crear.mutate(datos, opciones)
  })

  return (
    <Modal titulo={zona ? 'Editar zona' : 'Nueva zona'} onCerrar={onCerrar} bloqueado={enviando}>
      <form noValidate onSubmit={onSubmit} className="space-y-4" aria-busy={enviando}>
        <Campo id="zona-nombre" label="Nombre" error={errors.nombre?.message}>
          {(props) => (
            <input
              type="text"
              placeholder="Zona Norte"
              className={estiloControl}
              {...props}
              {...register('nombre')}
            />
          )}
        </Campo>

        <Controller
          control={control}
          name="dias_reparto"
          render={({ field }) => (
            <CasillasDias
              valor={field.value}
              onChange={field.onChange}
              onBlur={field.onBlur}
              error={errors.dias_reparto?.message}
            />
          )}
        />

        <div className="grid gap-4 sm:grid-cols-2">
          <Campo
            id="zona-hora-corte"
            label="Hora de corte"
            ayuda="Hasta esta hora del día anterior al reparto."
            error={errors.hora_corte?.message}
          >
            {(props) => (
              <input type="time" className={estiloControl} {...props} {...register('hora_corte')} />
            )}
          </Campo>
          <Campo
            id="zona-monto-minimo"
            label="Monto mínimo ($)"
            error={errors.monto_minimo?.message}
          >
            {(props) => (
              <input
                type="text"
                inputMode="decimal"
                placeholder="150000"
                className={estiloControl}
                {...props}
                {...register('monto_minimo')}
              />
            )}
          </Campo>
        </div>

        <AlertaError mensaje={errorGeneral} />
        <AccionesFormulario
          enviando={enviando}
          onCancelar={onCerrar}
          texto={zona ? 'Guardar cambios' : 'Crear zona'}
        />
      </form>
    </Modal>
  )
}
