import { useState } from 'react'

import { Campo } from '../../components/ui/Campo'
import { estiloControl } from '../../components/ui/estilos'
import { useDebounce } from '../../hooks/useDebounce'
import type { ComercioResumen } from '../../types/cliente'
import { useClientes } from './queries'

type Opcion = Pick<ComercioResumen, 'id' | 'nombre_fantasia'> & { zona?: { nombre: string } }

interface Props {
  id: string
  /** Id del comercio elegido como texto ('' si ninguno). */
  valor: string
  onChange: (valor: string) => void
  onBlur: () => void
  error?: string
  /** Comercio actual del usuario (al editar). Se ofrece aunque ya no esté activo. */
  actual?: ComercioResumen | null
}

function etiqueta(opcion: Opcion) {
  return opcion.zona ? `${opcion.nombre_fantasia} · ${opcion.zona.nombre}` : opcion.nombre_fantasia
}

/**
 * Selector de comercio para un usuario Cliente: busca por nombre o CUIT (con debounce) y
 * solo ofrece comercios activos (RN-09). Muestra hasta 20 resultados por búsqueda.
 */
export function SelectorComercio({ id, valor, onChange, onBlur, error, actual }: Props) {
  const [busqueda, setBusqueda] = useState('')
  const busquedaDemorada = useDebounce(busqueda, 300)
  const consulta = useClientes({ search: busquedaDemorada || undefined, activo: true })
  // El elegido se sigue mostrando aunque una búsqueda nueva no lo traiga.
  const [elegido, setElegido] = useState<Opcion | null>(actual ?? null)

  const resultados: Opcion[] = consulta.data?.results ?? []
  const opciones =
    elegido && !resultados.some((o) => o.id === elegido.id) ? [elegido, ...resultados] : resultados
  const hayMas = (consulta.data?.count ?? 0) > resultados.length

  const textoVacio = consulta.isPending
    ? 'Cargando comercios…'
    : consulta.isError
      ? 'No se pudieron cargar los comercios'
      : resultados.length === 0 && !elegido
        ? 'No hay comercios activos que coincidan'
        : 'Elegí un comercio'

  return (
    <div className="space-y-2 rounded-md bg-slate-50 p-3 ring-1 ring-slate-200">
      <div>
        <label htmlFor={`${id}-buscar`} className="mb-1 block text-sm font-medium text-slate-800">
          Buscar comercio
        </label>
        <input
          id={`${id}-buscar`}
          type="search"
          placeholder="Nombre o CUIT"
          className={estiloControl}
          value={busqueda}
          onChange={(e) => setBusqueda(e.target.value)}
        />
      </div>
      <Campo
        id={id}
        label="Comercio"
        error={error}
        ayuda={hayMas ? 'Hay más comercios: escribí para filtrar.' : undefined}
      >
        {(props) => (
          <select
            className={estiloControl}
            {...props}
            value={valor}
            onBlur={onBlur}
            onChange={(e) => {
              const id = e.target.value
              setElegido(opciones.find((o) => String(o.id) === id) ?? null)
              onChange(id)
            }}
          >
            <option value="">{textoVacio}</option>
            {opciones.map((o) => (
              <option key={o.id} value={String(o.id)}>
                {etiqueta(o)}
              </option>
            ))}
          </select>
        )}
      </Campo>
    </div>
  )
}
