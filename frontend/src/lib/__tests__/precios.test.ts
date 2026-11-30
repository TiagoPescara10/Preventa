import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { describe, expect, it } from 'vitest'

import {
  erroresPorFila,
  leerPrecio,
  MENSAJES_PRECIO,
  precioParaInput,
  resumirCambios,
  textoCambios,
} from '../precios'

describe('leerPrecio (convención argentina)', () => {
  it.each([
    // Sin separador de miles
    ['38500', '38500.00'],
    ['38500,5', '38500.50'],
    ['38500,50', '38500.50'],
    [' 0,01 ', '0.01'],
    ['9999999999,99', '9999999999.99'],
    // Punto seguido de exactamente 3 dígitos: separador de miles
    ['38.500', '38500.00'],
    ['1.250', '1250.00'],
    ['1.250.000', '1250000.00'],
    ['9.999.999.999', '9999999999.00'],
    // Miles con punto y decimal con coma
    ['38.500,50', '38500.50'],
    ['38.500,5', '38500.50'],
    ['1.250.000,99', '1250000.99'],
    // Punto seguido de 1 o 2 dígitos: decimal
    ['38.5', '38.50'],
    ['38.50', '38.50'],
    ['38500.50', '38500.50'],
    ['0.5', '0.50'],
    // Ceros a la izquierda
    ['0038500', '38500.00'],
  ])('%j es %s', (texto, precio) => {
    expect(leerPrecio(texto)).toEqual({ valido: true, precio })
  })

  it.each(['', '   '])('vacío (%j) quita el producto: precio null', (texto) => {
    expect(leerPrecio(texto)).toEqual({ valido: true, precio: null })
  })

  it.each(['0', '0,00', '0.0', '000', '-5', '-38.500'])('%j no es mayor a 0', (texto) => {
    expect(leerPrecio(texto)).toEqual({ valido: false, error: MENSAJES_PRECIO.mayorACero })
  })

  it.each([
    ['10,999', 'más de 2 decimales con coma'],
    ['38,500', 'coma seguida de 3 dígitos (la coma es siempre decimal)'],
    ['38.5000', 'punto seguido de 4 dígitos'],
    ['1234.567', 'grupo inicial de más de 3 dígitos'],
    ['1.25.000', 'grupo de miles de 2 dígitos'],
    ['1.2500', 'grupo de miles de 4 dígitos'],
    ['0.500', 'miles con grupo inicial 0'],
    ['1.250.00', 'miles seguidos de punto decimal'],
    ['38.500.5', 'miles seguidos de punto decimal'],
    ['1,250,000', 'coma como separador de miles'],
    ['38.500,', 'coma sin decimales'],
    ['.5', 'sin parte entera'],
    ['38.', 'punto sin dígitos'],
    ['abc', 'letras'],
    ['$ 100', 'signo $'],
    ['12345678901', 'más de 10 dígitos enteros'],
    ['12.345.678.901', 'más de 10 dígitos enteros con miles'],
  ])('%j es inválido (%s)', (texto) => {
    expect(leerPrecio(texto)).toEqual({ valido: false, error: MENSAJES_PRECIO.invalido })
  })

  it('el mensaje de ayuda explica la convención', () => {
    expect(MENSAJES_PRECIO.invalido).toBe(
      'Ingresá un precio válido: punto para los miles y coma para los centavos (por ejemplo 38.500 o 38.500,50).',
    )
  })
})

describe('precioParaInput', () => {
  it.each([
    ['38500.00', '38.500,00'],
    ['1250000.99', '1.250.000,99'],
    ['9999999999.99', '9.999.999.999,99'],
    ['500.50', '500,50'],
    ['1000.00', '1.000,00'],
    ['0.01', '0,01'],
    ['38500', '38.500,00'],
  ])('%j se muestra como %j', (precio, texto) => {
    expect(precioParaInput(precio)).toBe(texto)
  })

  it('null se muestra vacío', () => {
    expect(precioParaInput(null)).toBe('')
  })

  it.each(['38500.00', '1250000.99', '0.01', '1000.00'])(
    'lo que muestra se vuelve a leer igual (%j)',
    (precio) => {
      expect(leerPrecio(precioParaInput(precio))).toEqual({ valido: true, precio })
    },
  )
})

describe('resumirCambios', () => {
  const filas = [
    { productoId: 1, original: '38500.00' },
    { productoId: 2, original: null },
    { productoId: 3, original: '1000.00' },
    { productoId: 4, original: '500.00' },
  ]

  it('sin textos no hay cambios', () => {
    const r = resumirCambios(filas, {})
    expect(r.cambios).toEqual([])
    expect(r.modificados.size).toBe(0)
  })

  it('arma los cambios en el orden de las filas; vaciar quita; el mismo precio no cuenta', () => {
    const r = resumirCambios(filas, {
      4: '',
      1: '38500', // igual al guardado
      2: '1200,5',
      3: '1100',
    })

    expect(r.cambios).toEqual([
      { producto: 2, precio: '1200.50' },
      { producto: 3, precio: '1100.00' },
      { producto: 4, precio: null },
    ])
    expect([...r.modificados].sort()).toEqual([2, 3, 4])
    expect(r.invalidos).toEqual({})
  })

  it('un texto inválido cuenta como modificado y no se envía', () => {
    const r = resumirCambios(filas, { 1: 'abc', 2: '' })

    expect(r.cambios).toEqual([]) // el 2 ya no tenía precio: vacío no es cambio
    expect(r.invalidos).toEqual({ 1: MENSAJES_PRECIO.invalido })
    expect([...r.modificados]).toEqual([1])
  })

  it('ignora textos de productos que no están en la página', () => {
    expect(resumirCambios(filas, { 99: '10' }).cambios).toEqual([])
  })
})

describe('erroresPorFila', () => {
  const config = { headers: new AxiosHeaders() } as InternalAxiosRequestConfig
  const error = (status: number, data: unknown) =>
    new AxiosError('x', 'ERR', config, null, {
      status,
      data,
      statusText: '',
      headers: new AxiosHeaders(),
      config,
    })
  const enviados = [
    { producto: 10, precio: '1.00' },
    { producto: 20, precio: null },
    { producto: 30, precio: '0.50' },
  ]

  it('traduce la posición del ítem enviado al id del producto', () => {
    const e = error(400, {
      precios: {
        '0': { precio: ['El precio es demasiado grande.'] },
        '2': { producto: ['El producto no existe.'] },
      },
    })

    expect(erroresPorFila(e, enviados)).toEqual({
      10: 'El precio es demasiado grande.',
      30: 'El producto no existe.',
    })
  })

  it.each([
    ['otro status', error(409, { precios: { '0': { precio: ['x'] } } })],
    ['error que no es por ítem', error(400, { precios: ['Esta lista no puede estar vacía.'] })],
    ['sin precios', error(400, { detail: 'x' })],
    ['posición inexistente', error(400, { precios: { '7': { precio: ['x'] } } })],
    ['no es de axios', new Error('x')],
  ])('devuelve null con %s', (_, e) => {
    expect(erroresPorFila(e, enviados)).toBeNull()
  })
})

describe('textoCambios', () => {
  it('singular y plural', () => {
    expect(textoCambios(1)).toBe('1 cambio sin guardar')
    expect(textoCambios(3)).toBe('3 cambios sin guardar')
  })
})
