import { useState } from 'react'

import { Button } from '../../components/ui/Button'
import { estiloControl } from '../../components/ui/estilos'
import { Spinner } from '../../components/ui/Spinner'
import { useAuth } from '../../hooks/useAuth'
import { useDebounce } from '../../hooks/useDebounce'
import { traducirError } from '../../lib/errores'
import { ETIQUETA_ROL, ROLES } from '../../lib/roles'
import type { Rol, UsuarioAdmin } from '../../types/usuario'
import { ConfirmarEstado } from './ConfirmarEstado'
import { ModalCrearUsuario, ModalEditarUsuario } from './FormularioUsuario'
import { useUsuarios } from './queries'

const TAMANIO_PAGINA = 20

type FiltroEstado = '' | 'activos' | 'inactivos'

type Dialogo =
  | { tipo: 'crear' }
  | { tipo: 'editar'; usuario: UsuarioAdmin }
  | { tipo: 'estado'; usuario: UsuarioAdmin }
  | null

function Estado({ activo }: { activo: boolean }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${
        activo ? 'bg-emerald-50 text-emerald-800' : 'bg-slate-100 text-slate-600'
      }`}
    >
      {activo ? 'Activo' : 'Inactivo'}
    </span>
  )
}

function Acciones({
  usuario,
  onEditar,
  onCambiarEstado,
}: {
  usuario: UsuarioAdmin
  onEditar: () => void
  onCambiarEstado: () => void
}) {
  // El aria-label empieza con el texto visible y suma a quién afecta la acción.
  const accion = usuario.activo ? 'Desactivar' : 'Activar'
  return (
    <div className="flex gap-2">
      <Button
        variante="secundario"
        className="px-3 py-1.5"
        aria-label={`Editar ${usuario.email}`}
        onClick={onEditar}
      >
        Editar
      </Button>
      <Button
        variante="secundario"
        className="px-3 py-1.5"
        aria-label={`${accion} ${usuario.email}`}
        onClick={onCambiarEstado}
      >
        {accion}
      </Button>
    </div>
  )
}

/** Gestión de usuarios (solo ADMIN): listado con búsqueda y filtros, alta, edición y activación. */
export function UsuariosPage() {
  const { usuario: yo } = useAuth()
  const [busqueda, setBusqueda] = useState('')
  const [rol, setRol] = useState<Rol | ''>('')
  const [estado, setEstado] = useState<FiltroEstado>('')
  const [pagina, setPagina] = useState(1)
  const [dialogo, setDialogo] = useState<Dialogo>(null)

  const busquedaDemorada = useDebounce(busqueda, 300)

  // Cualquier cambio de filtro vuelve a la primera página.
  const claveFiltros = `${busquedaDemorada}|${rol}|${estado}`
  const [claveAnterior, setClaveAnterior] = useState(claveFiltros)
  if (claveAnterior !== claveFiltros) {
    setClaveAnterior(claveFiltros)
    setPagina(1)
  }

  const consulta = useUsuarios({
    search: busquedaDemorada || undefined,
    rol: rol || undefined,
    activo: estado === '' ? undefined : estado === 'activos',
    page: pagina,
  })

  const total = consulta.data?.count ?? 0
  const totalPaginas = Math.max(1, Math.ceil(total / TAMANIO_PAGINA))

  // Si la página quedó vacía (por ejemplo, al desactivar el último de la página con el
  // filtro "Activos"), el backend responde 404: se vuelve a la página anterior.
  const paginaInvalida = consulta.isError && traducirError(consulta.error).status === 404
  if (paginaInvalida && pagina > 1) setPagina(pagina - 1)

  const usuarios = consulta.data?.results ?? []
  const desde = total === 0 ? 0 : (pagina - 1) * TAMANIO_PAGINA + 1
  const hasta = Math.min(pagina * TAMANIO_PAGINA, total)
  const cerrar = () => setDialogo(null)
  const esYo = (u: UsuarioAdmin) => u.id === yo?.id

  return (
    <section className="space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Usuarios</h1>
        <Button onClick={() => setDialogo({ tipo: 'crear' })}>Nuevo usuario</Button>
      </div>

      <div role="search" className="grid gap-3 sm:grid-cols-[1fr_auto_auto]">
        <div>
          <label
            htmlFor="filtro-busqueda"
            className="mb-1 block text-sm font-medium text-slate-800"
          >
            Buscar
          </label>
          <input
            id="filtro-busqueda"
            type="search"
            placeholder="Nombre o email"
            className={estiloControl}
            value={busqueda}
            onChange={(e) => setBusqueda(e.target.value)}
          />
        </div>
        <div>
          <label htmlFor="filtro-rol" className="mb-1 block text-sm font-medium text-slate-800">
            Rol
          </label>
          <select
            id="filtro-rol"
            className={estiloControl}
            value={rol}
            onChange={(e) => setRol(e.target.value as Rol | '')}
          >
            <option value="">Todos</option>
            {ROLES.map((r) => (
              <option key={r} value={r}>
                {ETIQUETA_ROL[r]}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="filtro-estado" className="mb-1 block text-sm font-medium text-slate-800">
            Estado
          </label>
          <select
            id="filtro-estado"
            className={estiloControl}
            value={estado}
            onChange={(e) => setEstado(e.target.value as FiltroEstado)}
          >
            <option value="">Todos</option>
            <option value="activos">Activos</option>
            <option value="inactivos">Inactivos</option>
          </select>
        </div>
      </div>

      {consulta.isPending ? (
        <p role="status" className="flex items-center gap-2 text-slate-600">
          <Spinner /> Cargando usuarios…
        </p>
      ) : consulta.isError && !paginaInvalida ? (
        <div
          role="alert"
          className="rounded-md bg-red-50 p-4 text-sm text-red-800 ring-1 ring-red-200"
        >
          <p>{traducirError(consulta.error).mensaje}</p>
          <Button variante="secundario" className="mt-3" onClick={() => consulta.refetch()}>
            Reintentar
          </Button>
        </div>
      ) : usuarios.length === 0 ? (
        <p className="rounded-md bg-white p-6 text-center text-slate-600 ring-1 ring-slate-200">
          No hay usuarios que coincidan con la búsqueda.
        </p>
      ) : (
        <>
          {/* Escritorio: tabla */}
          <div className="hidden overflow-hidden rounded-lg bg-white ring-1 ring-slate-200 md:block">
            <table className="w-full text-left text-sm" aria-busy={consulta.isFetching}>
              <caption className="sr-only">Usuarios</caption>
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Nombre
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Email
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Rol
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    Estado
                  </th>
                  <th scope="col" className="px-4 py-3 font-medium">
                    <span className="sr-only">Acciones</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {usuarios.map((u) => (
                  <tr key={u.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">
                      {u.nombre}
                      {esYo(u) && <span className="ml-1 font-normal text-slate-500">(vos)</span>}
                    </td>
                    <td className="px-4 py-3 text-slate-700">{u.email}</td>
                    <td className="px-4 py-3 text-slate-700">{ETIQUETA_ROL[u.rol]}</td>
                    <td className="px-4 py-3">
                      <Estado activo={u.activo} />
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end">
                        <Acciones
                          usuario={u}
                          onEditar={() => setDialogo({ tipo: 'editar', usuario: u })}
                          onCambiarEstado={() => setDialogo({ tipo: 'estado', usuario: u })}
                        />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Celular: tarjetas */}
          <ul className="space-y-3 md:hidden" aria-label="Usuarios">
            {usuarios.map((u) => (
              <li key={u.id} className="rounded-lg bg-white p-4 ring-1 ring-slate-200">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900">
                      {u.nombre}
                      {esYo(u) && <span className="ml-1 font-normal text-slate-500">(vos)</span>}
                    </p>
                    <p className="truncate text-sm text-slate-600">{u.email}</p>
                    <p className="mt-1 text-sm text-slate-700">{ETIQUETA_ROL[u.rol]}</p>
                  </div>
                  <Estado activo={u.activo} />
                </div>
                <div className="mt-3">
                  <Acciones
                    usuario={u}
                    onEditar={() => setDialogo({ tipo: 'editar', usuario: u })}
                    onCambiarEstado={() => setDialogo({ tipo: 'estado', usuario: u })}
                  />
                </div>
              </li>
            ))}
          </ul>

          <nav
            aria-label="Paginación"
            className="flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600"
          >
            <p aria-live="polite">
              {desde}–{hasta} de {total} · Página {pagina} de {totalPaginas}
            </p>
            <div className="flex gap-2">
              <Button
                variante="secundario"
                onClick={() => setPagina((p) => p - 1)}
                disabled={!consulta.data?.previous || consulta.isFetching}
              >
                Anterior
              </Button>
              <Button
                variante="secundario"
                onClick={() => setPagina((p) => p + 1)}
                disabled={!consulta.data?.next || consulta.isFetching}
              >
                Siguiente
              </Button>
            </div>
          </nav>
        </>
      )}

      {dialogo?.tipo === 'crear' && <ModalCrearUsuario onCerrar={cerrar} />}
      {dialogo?.tipo === 'editar' && (
        <ModalEditarUsuario usuario={dialogo.usuario} onCerrar={cerrar} />
      )}
      {dialogo?.tipo === 'estado' && (
        <ConfirmarEstado usuario={dialogo.usuario} onCerrar={cerrar} />
      )}
    </section>
  )
}
