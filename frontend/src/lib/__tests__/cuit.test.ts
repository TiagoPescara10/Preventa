import { describe, expect, it } from 'vitest'

import { analizarCuit, digitoVerificadorCuit, MENSAJES_CUIT, normalizarCuit } from '../cuit'
import { clienteSchema } from '../schemas'

// Los mismos casos que backend/core/tests/test_validators.py.

describe('CUIT', () => {
  it.each([
    ['20-12345678-6', '20-12345678-6'],
    ['20123456786', '20-12345678-6'],
    ['  30-71234567-1 ', '30-71234567-1'],
    ['30712345671', '30-71234567-1'],
    ['27-38495061-8', '27-38495061-8'],
    ['30-50001091-2', '30-50001091-2'],
    ['20-00000000-1', '20-00000000-1'],
    ['23000000019', '23-00000001-9'],
  ])('%s es valido y se normaliza a %s', (entrada, normalizado) => {
    expect(analizarCuit(entrada)).toEqual({ valido: true, cuit: normalizado })
    expect(normalizarCuit(entrada)).toBe(normalizado)
  })

  it.each([
    '',
    '20-12345678', // falta el verificador
    '2012345678', // 10 dígitos
    '201234567860', // 12 dígitos
    '20.12345678.6', // separador que no es guion
    '20 12345678 6',
    '2O-12345678-6', // letra O en vez de cero
    '20-1234567-86', // guiones en otro lugar
  ])('%j tiene formato invalido', (entrada) => {
    expect(analizarCuit(entrada)).toEqual({ valido: false, error: 'formato' })
  })

  it.each([
    '20-12345678-7', // verificador correcto: 6
    '30-71234567-0', // verificador correcto: 1
    '20-12345693-0', // ningún verificador es válido para esta base (el módulo da 10)
    '20-12345693-9',
  ])('%s tiene el digito verificador incorrecto', (entrada) => {
    expect(analizarCuit(entrada)).toEqual({ valido: false, error: 'verificador' })
  })

  it('calcula el digito verificador', () => {
    expect(digitoVerificadorCuit('2012345678')).toBe(6)
    expect(digitoVerificadorCuit('2000000000')).toBe(1)
    expect(digitoVerificadorCuit('2012345693')).toBeNull()
  })

  it('normalizarCuit deja sin cambios un CUIT invalido', () => {
    expect(normalizarCuit('123')).toBe('123')
  })

  it('el esquema de cliente usa los mismos mensajes que el backend', () => {
    const base = {
      razon_social: 'Rosa Gómez S.R.L.',
      nombre_fantasia: 'Almacén Doña Rosa',
      direccion: 'San Martín 450',
      localidad: 'Villa María',
      telefono: '0353 452-1234',
      zona: '1',
    }
    const mensaje = (cuit: string) =>
      clienteSchema.safeParse({ ...base, cuit }).error?.issues.find((i) => i.path[0] === 'cuit')
        ?.message

    expect(mensaje('30712345671')).toBeUndefined()
    expect(mensaje('')).toBe('Ingresá el CUIT')
    expect(mensaje('30-7123456')).toBe(MENSAJES_CUIT.formato)
    expect(mensaje('30-71234567-2')).toBe(MENSAJES_CUIT.verificador)
  })
})
