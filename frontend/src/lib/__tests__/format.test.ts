import { describe, expect, it } from 'vitest'

import { formatearFecha, formatearDiaCorto, formatearFechaHora, formatearMoneda } from '../format'

describe('formatearMoneda', () => {
  it('formatea en pesos argentinos', () => {
    expect(formatearMoneda(38500)).toMatch(/\$\s?38\.500,00/)
  })
})

describe('formatearFecha', () => {
  it('muestra el dia de la semana en espanol', () => {
    expect(formatearFecha('2026-12-01')).toContain('martes')
  })
})

describe('formatearFechaHora', () => {
  it('muestra dia, fecha y hora en hora de Cordoba', () => {
    expect(formatearFechaHora('2026-12-07T18:00:00-03:00')).toBe(
      'lunes, 7 de diciembre a las 18:00',
    )
  })

  it('convierte desde UTC', () => {
    expect(formatearFechaHora('2026-12-07T21:00:00Z')).toBe('lunes, 7 de diciembre a las 18:00')
  })

  it('usa 24 horas y la medianoche como 00:00', () => {
    expect(formatearFechaHora('2026-12-07T00:00:00-03:00')).toBe(
      'lunes, 7 de diciembre a las 00:00',
    )
  })
})

describe('formatearDiaCorto', () => {
  it('muestra el día de la semana y día/mes', () => {
    expect(formatearDiaCorto('2026-12-03')).toBe('jueves 3/12')
    expect(formatearDiaCorto('2027-01-15')).toBe('viernes 15/1')
  })
})
