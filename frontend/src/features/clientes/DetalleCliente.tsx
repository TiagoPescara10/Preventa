import { Button } from '../../components/ui/Button'
import { EtiquetaEstado } from '../../components/ui/EtiquetaEstado'
import { Modal } from '../../components/ui/Modal'
import type { Cliente } from '../../types/cliente'

/** Detalle de un comercio, solo lectura (lo usan ADMIN y OPERADOR). */
export function DetalleCliente({ cliente, onCerrar }: { cliente: Cliente; onCerrar: () => void }) {
  const filas: [string, string][] = [
    ['Razón social', cliente.razon_social],
    ['CUIT', cliente.cuit],
    ['Dirección', cliente.direccion],
    ['Localidad', cliente.localidad],
    ['Teléfono', cliente.telefono],
    ['Zona', cliente.zona.nombre],
    ['Lista de precios', cliente.lista_precios.nombre],
  ]
  return (
    <Modal titulo={cliente.nombre_fantasia} onCerrar={onCerrar}>
      <div className="mb-3">
        <EtiquetaEstado activo={cliente.activo} />
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2 text-sm">
        {filas.map(([nombre, valor]) => (
          <div key={nombre} className="contents">
            <dt className="text-slate-500">{nombre}</dt>
            <dd className="break-words text-slate-900">{valor}</dd>
          </div>
        ))}
      </dl>
      <div className="mt-6 flex justify-end">
        <Button variante="secundario" onClick={onCerrar}>
          Cerrar
        </Button>
      </div>
    </Modal>
  )
}
