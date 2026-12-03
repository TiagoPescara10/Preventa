import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { Pedido } from '../../../types/pedido'
import { esperarSinViolaciones } from '../../../test/axe'
import { DetallePedido } from '../DetallePedido'
import { PEDIDO } from './datos'

const ENTREGADO: Pedido = {
  ...PEDIDO,
  estado: 'ENTREGADO',
  puede_modificar: false,
  historial: [
    ...PEDIDO.historial,
    {
      estado_anterior: 'CONFIRMADO',
      estado_nuevo: 'EN_PREPARACION',
      usuario: 'Operador',
      fecha: '2026-12-07T19:00:00-03:00',
      motivo: '',
    },
    {
      estado_anterior: 'EN_PREPARACION',
      estado_nuevo: 'DESPACHADO',
      usuario: 'Operador',
      fecha: '2026-12-08T07:30:00-03:00',
      motivo: '',
    },
    {
      estado_anterior: 'DESPACHADO',
      estado_nuevo: 'ENTREGADO',
      usuario: 'Operador',
      fecha: '2026-12-08T11:05:00-03:00',
      motivo: '',
    },
  ],
}

describe('DetallePedido', () => {
  it('encabezado con número, estado, fecha de entrega, total y contenido', () => {
    render(<DetallePedido pedido={PEDIDO} />)

    const encabezado = screen.getByRole('banner')
    expect(within(encabezado).getByRole('heading', { level: 1 })).toHaveTextContent('Pedido A-1001')
    expect(encabezado).toHaveTextContent('Confirmado')
    expect(encabezado).toHaveTextContent('martes, 8 de diciembre')
    expect(encabezado).toHaveTextContent(/Total\$\s97\.000,00/)
    expect(encabezado).toHaveTextContent('2 productos · 3 bultos')
    expect(encabezado).not.toHaveTextContent('Almacén Doña Rosa')
  })

  it('cada ítem muestra producto, cantidad, precio unitario y subtotal', () => {
    render(<DetallePedido pedido={PEDIDO} />)

    const items = screen.getByRole('list', { name: 'Productos del pedido' })
    const yerba = within(items).getByRole('listitem', { name: 'Yerba 1kg' })
    expect(yerba).toHaveTextContent('Bulto x10')
    expect(yerba).toHaveTextContent(/2 bultos × \$\s38\.500,00/)
    expect(yerba).toHaveTextContent(/Subtotal: \$\s77\.000,00/)
    expect(within(items).getByRole('listitem', { name: 'Aceite 900ml' })).toHaveTextContent(
      /1 bulto × \$\s20\.000,00/,
    )
  })

  it('el historial es una línea de tiempo con fecha y estado, del primero al último', () => {
    render(<DetallePedido pedido={ENTREGADO} />)

    const pasos = within(screen.getByRole('list', { name: 'Historial de estados' })).getAllByRole(
      'listitem',
    )
    expect(pasos.map((p) => p.querySelector('p')!.textContent)).toEqual([
      'Pedido confirmado',
      'En preparación',
      'Despachado',
      'Entregado',
    ])
    expect(pasos[0]).toHaveTextContent('martes, 1 de diciembre a las 10:15')
    expect(pasos[3]!.querySelector('time')).toHaveAttribute('datetime', '2026-12-08T11:05:00-03:00')
  })

  it('muestra el motivo cuando lo hay', () => {
    const cancelado: Pedido = {
      ...PEDIDO,
      estado: 'CANCELADO',
      puede_modificar: false,
      historial: [
        ...PEDIDO.historial,
        {
          estado_anterior: 'CONFIRMADO',
          estado_nuevo: 'CANCELADO',
          usuario: 'Admin',
          fecha: '2026-12-07T20:00:00-03:00',
          motivo: 'El cliente cerró por vacaciones.',
        },
      ],
    }
    render(<DetallePedido pedido={cancelado} />)

    expect(screen.getByText('Motivo: El cliente cerró por vacaciones.')).toBeInTheDocument()
    expect(screen.getAllByText('Cancelado')).toHaveLength(2) // etiqueta y línea de tiempo
  })

  it('si se puede modificar avisa hasta cuándo', () => {
    render(<DetallePedido pedido={PEDIDO} />)

    expect(
      screen.getByText(
        'Podés modificarlo o cancelarlo hasta el lunes, 7 de diciembre a las 18:00.',
      ),
    ).toBeInTheDocument()
  })

  it('si no se puede modificar no muestra el aviso', () => {
    render(<DetallePedido pedido={ENTREGADO} />)

    expect(screen.queryByText(/Podés modificarlo/)).not.toBeInTheDocument()
  })

  it('deja el lugar para las acciones (HU-12)', () => {
    render(<DetallePedido pedido={PEDIDO} acciones={<button>Modificar</button>} />)

    expect(screen.getByRole('button', { name: 'Modificar' })).toBeInTheDocument()
  })

  it('para el panel del operador: comercio visible y título h2', () => {
    render(<DetallePedido pedido={PEDIDO} mostrarComercio nivelTitulo="h2" />)

    expect(screen.getByRole('heading', { level: 2, name: 'Pedido A-1001' })).toBeInTheDocument()
    expect(screen.getByRole('banner')).toHaveTextContent('Almacén Doña Rosa')
  })

  it('muestra las observaciones solo si las hay', () => {
    const { rerender } = render(<DetallePedido pedido={PEDIDO} />)
    expect(screen.queryByRole('heading', { name: 'Observaciones' })).not.toBeInTheDocument()

    rerender(<DetallePedido pedido={{ ...PEDIDO, observaciones: 'Dejar en la puerta' }} />)
    expect(screen.getByText('Dejar en la puerta')).toBeInTheDocument()
  })
})

describe('accesibilidad del detalle (axe-core)', () => {
  it.each([
    ['confirmado, modificable', PEDIDO],
    ['entregado, con historial', ENTREGADO],
  ])('%s', async (_, pedido) => {
    render(<DetallePedido pedido={pedido} mostrarComercio />)
    await esperarSinViolaciones()
  })
})
