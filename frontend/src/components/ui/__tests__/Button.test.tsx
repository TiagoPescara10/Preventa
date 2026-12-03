/// <reference types="node" />
// El último test recorre el código fuente, así que usa las APIs de Node.
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'

import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { Button } from '../Button'
import { estiloPrimario, filaChips } from '../estilos'

describe('Button', () => {
  it('muestra el texto y responde al click', async () => {
    const onClick = vi.fn()
    render(<Button onClick={onClick}>Confirmar pedido</Button>)

    await userEvent.click(screen.getByRole('button', { name: 'Confirmar pedido' }))

    expect(onClick).toHaveBeenCalledOnce()
  })

  it('el primario usa el marino de la marca, con texto blanco y hover más claro', () => {
    render(<Button>Ingresar</Button>)

    expect(screen.getByRole('button')).toHaveClass(
      'bg-marca-marino',
      'text-white',
      'hover:bg-marca-marino-hover',
    )
  })

  it.each(['primario', 'secundario', 'peligro'] as const)(
    'el %s tiene un anillo de foco visible, separado del botón',
    (variante) => {
      render(<Button variante={variante}>Acción</Button>)

      const boton = screen.getByRole('button')
      expect(boton).toHaveClass('focus-visible:ring-2', 'focus-visible:ring-offset-2')
      expect(boton.className).toMatch(/focus-visible:ring-(marca-marino|slate-900)\b/)
    },
  )
})

describe('Button sobre fondo oscuro', () => {
  it('cambia el anillo de foco a blanco, con margen marino', () => {
    render(
      <Button variante="secundario" sobreFondoOscuro>
        Confirmar
      </Button>,
    )

    const boton = screen.getByRole('button')
    expect(boton).toHaveClass('focus-visible:ring-white', 'focus-visible:ring-offset-marca-marino')
    expect(boton).not.toHaveClass('focus-visible:ring-marca-marino')
  })
})

/** Archivos .ts y .tsx de src cuyo contenido cumple `patron` (sin contar los tests). */
function archivosCon(patron: RegExp): string[] {
  const encontrados: string[] = []
  const recorrer = (carpeta: string) => {
    for (const nombre of readdirSync(carpeta)) {
      const ruta = join(carpeta, nombre)
      if (statSync(ruta).isDirectory()) {
        if (nombre !== '__tests__') recorrer(ruta)
      } else if (/\.tsx?$/.test(nombre) && patron.test(readFileSync(ruta, 'utf8'))) {
        encontrados.push(ruta)
      }
    }
  }
  recorrer(resolve(process.cwd(), 'src'))
  return encontrados
}

describe('colores de la marca en toda la app', () => {
  it('ningún botón o link primario quedó con el negro anterior', () => {
    // El primario de antes: fondo slate-900, texto blanco y hover slate-700. Los que se
    // ven como botón primario usan estiloPrimario (components/ui/estilos.ts).
    expect(archivosCon(/bg-slate-900[^'"`]*text-white[^'"`]*hover:bg-slate-700/)).toEqual([])
    expect(estiloPrimario).toContain('bg-marca-marino')
  })

  it('el negro anterior solo queda en el fondo del modal', () => {
    // Menú activo, chips elegidos y barra de acciones en lote usan estiloSeleccionado.
    // El fondo semitransparente del modal (bg-slate-900/50) queda como está.
    expect(archivosCon(/bg-slate-900(?!\/)/)).toEqual([])
  })
})

describe('filas de chips', () => {
  it('dejan lugar al anillo de foco, que sobresale 4 px, sin mover los chips', () => {
    // overflow-x-auto recorta también arriba y abajo: sin padding, el anillo se corta.
    const clases = filaChips.split(' ')
    expect(clases).toEqual(expect.arrayContaining(['overflow-x-auto', 'py-1', '-mt-1']))
    expect(clases).toEqual(expect.arrayContaining(['sm:px-1', 'sm:-mx-1']))
  })

  it('las tres filas de chips usan filaChips', () => {
    expect(archivosCon(/overflow-x-auto px-4 pb-1/)).toEqual([])
  })
})
