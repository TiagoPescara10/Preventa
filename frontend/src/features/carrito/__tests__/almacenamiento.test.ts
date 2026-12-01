import { afterEach, describe, expect, it, vi } from 'vitest'

import {
  aCentavos,
  acotarCantidad,
  borrarCarrito,
  claveCarrito,
  guardarCarrito,
  leerCarrito,
  type LineaCarrito,
} from '../almacenamiento'

const YERBA: LineaCarrito = {
  producto: 1,
  codigo: 'YER-1',
  nombre: 'Yerba 1kg',
  presentacion: 'Bulto x10',
  precio: '38500.00',
  cantidad: 2,
}

afterEach(() => {
  localStorage.clear()
  vi.restoreAllMocks()
})

describe('persistencia del carrito', () => {
  it('guarda y recupera el carrito de cada usuario por separado', () => {
    guardarCarrito(1, [YERBA])
    guardarCarrito(2, [{ ...YERBA, cantidad: 9 }])

    expect(leerCarrito(1)).toEqual([YERBA])
    expect(leerCarrito(2)[0]!.cantidad).toBe(9)
    expect(leerCarrito(3)).toEqual([])
  })

  it('guardar un carrito vacío borra la clave', () => {
    guardarCarrito(1, [YERBA])
    guardarCarrito(1, [])

    expect(localStorage.getItem(claveCarrito(1))).toBeNull()
  })

  it('borrarCarrito lo elimina', () => {
    guardarCarrito(1, [YERBA])
    borrarCarrito(1)

    expect(leerCarrito(1)).toEqual([])
  })

  it.each([
    ['JSON roto', '{no es json'],
    ['un objeto en vez de una lista', '{"producto": 1}'],
  ])('con %s devuelve un carrito vacío', (_caso, crudo) => {
    localStorage.setItem(claveCarrito(1), crudo)

    expect(leerCarrito(1)).toEqual([])
  })

  it('descarta renglones inválidos y productos repetidos', () => {
    const guardado = [
      YERBA,
      { ...YERBA, cantidad: 5 }, // repetido
      { ...YERBA, producto: 2, cantidad: 0 },
      { ...YERBA, producto: 3, cantidad: 1000 },
      { ...YERBA, producto: 4, cantidad: 1.5 },
      { ...YERBA, producto: 5, precio: 'gratis' },
      { producto: 6 },
      { ...YERBA, producto: 7, cantidad: 999 },
    ]
    localStorage.setItem(claveCarrito(1), JSON.stringify(guardado))

    expect(leerCarrito(1).map((l) => [l.producto, l.cantidad])).toEqual([
      [1, 2],
      [7, 999],
    ])
  })

  it('si el navegador no deja leer ni escribir, no rompe', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
      throw new Error('SecurityError')
    })
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
      throw new Error('QuotaExceededError')
    })
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => {
      throw new Error('SecurityError')
    })

    expect(leerCarrito(1)).toEqual([])
    expect(() => guardarCarrito(1, [YERBA])).not.toThrow()
    expect(() => guardarCarrito(1, [])).not.toThrow()
    expect(() => borrarCarrito(1)).not.toThrow()
  })
})

describe('cantidades y montos', () => {
  it.each([
    [0, 1],
    [1, 1],
    [999, 999],
    [1000, 999],
    [-5, 1],
    [3.7, 3],
  ])('acotarCantidad(%s) = %s', (entrada, esperado) => {
    expect(acotarCantidad(entrada)).toBe(esperado)
  })

  it('pasa a centavos sin errores de coma flotante', () => {
    expect(aCentavos('0.10') * 3).toBe(30)
    expect(aCentavos('1250000.50')).toBe(125000050)
  })
})
