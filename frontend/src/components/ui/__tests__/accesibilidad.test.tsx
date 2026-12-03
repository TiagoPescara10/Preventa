import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'

import { ESTADOS_PEDIDO } from '../../../features/pedidos/estados'
import { EtiquetaEstadoPedido } from '../../../features/pedidos/EtiquetaEstadoPedido'
import { esperarSinViolaciones } from '../../../test/axe'
import { AlertaError } from '../AlertaError'
import { Button } from '../Button'
import { Campo } from '../Campo'
import { DialogoConfirmacion } from '../DialogoConfirmacion'
import { estiloControl } from '../estilos'
import { Modal } from '../Modal'
import { Pestanas } from '../Pestanas'

/** Accesibilidad automática (axe-core) de las piezas compartidas (issue #95). */
describe('accesibilidad de components/ui (axe-core)', () => {
  it('Modal con un formulario y errores de validación', async () => {
    render(
      <Modal titulo="Nuevo cliente" onCerrar={vi.fn()}>
        <form noValidate className="space-y-4">
          <Campo id="nombre" label="Nombre de fantasía" error="Ingresá el nombre">
            {(props) => <input {...props} className={estiloControl} />}
          </Campo>
          <Campo id="zona" label="Zona" ayuda="La zona define los días de reparto.">
            {(props) => (
              <select {...props} className={estiloControl}>
                <option value="">Elegí una zona</option>
                <option value="1">Norte</option>
              </select>
            )}
          </Campo>
          <AlertaError mensaje="No se pudo guardar el cliente." />
          <Button type="submit">Guardar</Button>
        </form>
      </Modal>,
    )

    expect(screen.getByRole('dialog', { name: 'Nuevo cliente' })).toBeInTheDocument()
    await esperarSinViolaciones()
  })

  it('DialogoConfirmacion con el error de la acción', async () => {
    render(
      <DialogoConfirmacion
        titulo="¿Desactivar la zona Norte?"
        textoConfirmar="Desactivar"
        variante="peligro"
        pendiente={false}
        error="La zona tiene clientes activos."
        onConfirmar={vi.fn()}
        onCerrar={vi.fn()}
      >
        <p>Los clientes de la zona no van a poder hacer pedidos.</p>
      </DialogoConfirmacion>,
    )

    await esperarSinViolaciones()
  })

  it('Pestanas, antes y después de cambiar de pestaña', async () => {
    function Prueba() {
      const [activa, setActiva] = useState<'productos' | 'categorias'>('productos')
      return (
        <Pestanas
          etiqueta="Secciones de productos"
          pestanas={[
            { id: 'productos', titulo: 'Productos' },
            { id: 'categorias', titulo: 'Categorías' },
          ]}
          activa={activa}
          onCambiar={setActiva}
        >
          <p>Contenido de {activa}</p>
        </Pestanas>
      )
    }
    render(<Prueba />)
    await esperarSinViolaciones()

    await userEvent.setup().click(screen.getByRole('tab', { name: 'Categorías' }))
    await esperarSinViolaciones()
  })

  it('botones de todas las variantes y etiquetas de todos los estados del pedido', async () => {
    render(
      <div>
        <Button>Guardar</Button>
        <Button variante="secundario">Cancelar</Button>
        <Button variante="peligro">Eliminar</Button>
        <Button disabled>Guardando…</Button>
        <ul>
          {ESTADOS_PEDIDO.map((estado) => (
            <li key={estado}>
              <EtiquetaEstadoPedido estado={estado} />
            </li>
          ))}
        </ul>
      </div>,
    )

    await esperarSinViolaciones()
  })
})
