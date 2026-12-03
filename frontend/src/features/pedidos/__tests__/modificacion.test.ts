import { describe, expect, it } from 'vitest'

import {
  avisoDeBloqueo,
  cambiosEntre,
  describirCambio,
  esquemaCancelacion,
  lineasDe,
  motivoObligatorio,
} from '../modificacion'
import { PEDIDO } from './datos'

const CORTE = Date.parse(PEDIDO.corte)

describe('cambios del editor', () => {
  it('los ítems pasan a renglones con el precio que tienen en el pedido', () => {
    expect(lineasDe(PEDIDO.items)[0]).toEqual({
      producto: 10,
      codigo: 'YER-1',
      nombre: 'Yerba 1kg',
      presentacion: 'Bulto x10',
      precio: '38500.00',
      cantidad: 2,
    })
  })

  it('sin tocar nada no hay cambios', () => {
    expect(cambiosEntre(PEDIDO.items, lineasDe(PEDIDO.items))).toEqual([])
  })

  it('detecta cantidades cambiadas, productos nuevos y quitados', () => {
    const [yerba] = lineasDe(PEDIDO.items)
    const azucar = { ...yerba!, producto: 30, nombre: 'Azúcar', cantidad: 4 }

    expect(cambiosEntre(PEDIDO.items, [{ ...yerba!, cantidad: 5 }, azucar])).toEqual([
      { producto: 10, nombre: 'Yerba 1kg', antes: 2, despues: 5 },
      { producto: 30, nombre: 'Azúcar', antes: 0, despues: 4 },
      { producto: 20, nombre: 'Aceite 900ml', antes: 1, despues: 0 },
    ])
  })

  it('describe cada cambio en palabras', () => {
    expect(describirCambio({ producto: 1, nombre: 'Yerba', antes: 2, despues: 5 })).toBe(
      'Yerba: de 2 a 5 bultos',
    )
    expect(describirCambio({ producto: 1, nombre: 'Yerba', antes: 0, despues: 1 })).toBe(
      'Yerba: agregado, 1 bulto',
    )
    expect(describirCambio({ producto: 1, nombre: 'Yerba', antes: 3, despues: 0 })).toBe(
      'Yerba: quitado (tenía 3 bultos)',
    )
  })
})

describe('motivo de la cancelación (RN-11)', () => {
  it('es opcional antes del corte y obligatorio desde el minuto del corte', () => {
    expect(motivoObligatorio(PEDIDO, CORTE - 60_000)).toBe(false)
    expect(motivoObligatorio(PEDIDO, CORTE)).toBe(true)
  })

  it('es obligatorio con el pedido en preparación aunque falte para el corte', () => {
    expect(motivoObligatorio({ ...PEDIDO, estado: 'EN_PREPARACION' }, CORTE - 60_000)).toBe(true)
  })

  it('el esquema exige texto (no solo espacios) cuando es obligatorio', () => {
    expect(esquemaCancelacion(true).safeParse({ motivo: '   ' }).success).toBe(false)
    expect(esquemaCancelacion(true).safeParse({ motivo: 'Cerró' }).success).toBe(true)
    expect(esquemaCancelacion(false).safeParse({ motivo: '' }).success).toBe(true)
  })

  it('el motivo tiene hasta 500 caracteres', () => {
    expect(esquemaCancelacion(false).safeParse({ motivo: 'x'.repeat(500) }).success).toBe(true)
    expect(esquemaCancelacion(false).safeParse({ motivo: 'x'.repeat(501) }).success).toBe(false)
  })
})

describe('aviso de bloqueo', () => {
  const bloqueado = { ...PEDIDO, puede_modificar: false, puede_cancelar: false }

  it('no dice nada si se puede modificar o si el pedido ya siguió su camino', () => {
    expect(avisoDeBloqueo(PEDIDO, 'cliente')).toBeNull()
    expect(avisoDeBloqueo({ ...bloqueado, estado: 'DESPACHADO' }, 'cliente')).toBeNull()
    expect(avisoDeBloqueo({ ...bloqueado, estado: 'CANCELADO' }, 'distribuidora')).toBeNull()
  })

  it('al cliente pasado el corte le dice hasta cuándo era y que hable con la distribuidora', () => {
    expect(avisoDeBloqueo(bloqueado, 'cliente')).toBe(
      'Ya pasó el corte (lunes, 7 de diciembre a las 18:00): ya no se puede modificar ni ' +
        'cancelar. Si necesitás cambiarlo, comunicate con la distribuidora.',
    )
  })

  it('a la distribuidora le dice si todavía puede cancelar o si solo puede un administrador', () => {
    const enPreparacion = { ...bloqueado, estado: 'EN_PREPARACION' as const }
    expect(avisoDeBloqueo({ ...enPreparacion, puede_cancelar: true }, 'distribuidora')).toBe(
      'El pedido ya está en preparación: ya no se puede modificar. Todavía se puede cancelar, con el motivo.',
    )
    expect(avisoDeBloqueo(enPreparacion, 'distribuidora')).toBe(
      'El pedido ya está en preparación: ya no se puede modificar, y solo un administrador puede cancelarlo.',
    )
  })
})
