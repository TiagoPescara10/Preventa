import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it } from 'vitest'

import { Pestanas } from '../Pestanas'

const PESTANAS = [
  { id: 'a', titulo: 'Uno' },
  { id: 'b', titulo: 'Dos' },
  { id: 'c', titulo: 'Tres' },
] as const

function Ejemplo() {
  const [activa, setActiva] = useState<'a' | 'b' | 'c'>('a')
  return (
    <Pestanas etiqueta="Secciones" pestanas={PESTANAS} activa={activa} onCambiar={setActiva}>
      <p>Contenido {activa}</p>
    </Pestanas>
  )
}

describe('Pestanas', () => {
  it('tiene roles tablist, tab y tabpanel conectados', () => {
    render(<Ejemplo />)

    expect(screen.getByRole('tablist', { name: 'Secciones' })).toBeInTheDocument()
    const uno = screen.getByRole('tab', { name: 'Uno' })
    expect(uno).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tab', { name: 'Dos' })).toHaveAttribute('aria-selected', 'false')
    const panel = screen.getByRole('tabpanel', { name: 'Uno' })
    expect(uno).toHaveAttribute('aria-controls', panel.id)
    expect(panel).toHaveTextContent('Contenido a')
  })

  it('solo la pestaña activa está en el orden de Tab', () => {
    render(<Ejemplo />)

    expect(screen.getByRole('tab', { name: 'Uno' })).toHaveAttribute('tabindex', '0')
    expect(screen.getByRole('tab', { name: 'Dos' })).toHaveAttribute('tabindex', '-1')
  })

  it('cambia con clic', async () => {
    render(<Ejemplo />)
    const user = userEvent.setup()

    await user.click(screen.getByRole('tab', { name: 'Dos' }))

    expect(screen.getByRole('tab', { name: 'Dos' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('tabpanel', { name: 'Dos' })).toHaveTextContent('Contenido b')
  })

  it('las flechas, Inicio y Fin mueven el foco y la selección (dando la vuelta)', async () => {
    render(<Ejemplo />)
    const user = userEvent.setup()
    await user.click(screen.getByRole('tab', { name: 'Uno' }))

    await user.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'Dos' })).toHaveFocus()
    expect(screen.getByRole('tabpanel')).toHaveTextContent('Contenido b')

    await user.keyboard('{End}')
    expect(screen.getByRole('tab', { name: 'Tres' })).toHaveFocus()

    await user.keyboard('{ArrowRight}')
    expect(screen.getByRole('tab', { name: 'Uno' })).toHaveFocus()

    await user.keyboard('{ArrowLeft}')
    expect(screen.getByRole('tab', { name: 'Tres' })).toHaveFocus()

    await user.keyboard('{Home}')
    expect(screen.getByRole('tab', { name: 'Uno' })).toHaveFocus()
    expect(screen.getByRole('tabpanel')).toHaveTextContent('Contenido a')
  })
})
