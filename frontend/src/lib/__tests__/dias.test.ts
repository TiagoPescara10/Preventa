import { describe, expect, it } from 'vitest'

import { abreviarDias, formatearHora, nombrarDias } from '../dias'

describe('dias de reparto', () => {
  it('abrevia los dias en orden de la semana', () => {
    expect(abreviarDias([4, 1])).toBe('Mar, Vie')
    expect(abreviarDias([0, 1, 2, 3, 4, 5])).toBe('Lun, Mar, Mié, Jue, Vie, Sáb')
    expect(abreviarDias([])).toBe('')
  })

  it('nombra los dias completos', () => {
    expect(nombrarDias([5, 2])).toBe('Miércoles, Sábado')
  })

  it('formatea la hora de corte sin segundos', () => {
    expect(formatearHora('18:00:00')).toBe('18:00')
    expect(formatearHora('07:30')).toBe('07:30')
  })
})
