import { describe, expect, it } from 'vitest'

import { productoSchema, STOCK_MAXIMO, stockSchema } from '../schemas'

function errorDeStock(valor: string) {
  const r = stockSchema.safeParse({ stock_disponible: valor })
  return r.success ? null : r.error.issues[0].message
}

describe('stock (entero >= 0, como el backend)', () => {
  it.each(['0', '12', ' 40 ', String(STOCK_MAXIMO)])('acepta %j', (valor) => {
    expect(errorDeStock(valor)).toBeNull()
  })

  it.each([
    ['', 'Ingresá el stock'],
    ['  ', 'Ingresá el stock'],
    ['-1', 'El stock no puede ser negativo'],
    ['2.5', 'El stock tiene que ser un número entero'],
    ['2,5', 'El stock tiene que ser un número entero'],
    ['diez', 'El stock tiene que ser un número entero'],
    ['1e3', 'El stock tiene que ser un número entero'],
    [String(STOCK_MAXIMO + 1), 'El stock es demasiado grande'],
  ])('rechaza %j: %s', (valor, mensaje) => {
    expect(errorDeStock(valor)).toBe(mensaje)
  })
})

describe('productoSchema', () => {
  const valido = {
    codigo: ' GAL-001 ',
    nombre: 'Galletitas de agua',
    presentacion: 'Bulto x20',
    categoria: '2',
    stock_disponible: '0',
  }

  it('acepta un producto válido y recorta espacios', () => {
    expect(productoSchema.parse(valido).codigo).toBe('GAL-001')
  })

  it.each([
    ['codigo', '', 'Ingresá el código'],
    ['codigo', 'x'.repeat(31), 'No puede superar los 30 caracteres'],
    ['nombre', ' ', 'Ingresá el nombre'],
    ['nombre', 'x'.repeat(151), 'No puede superar los 150 caracteres'],
    ['presentacion', '', 'Ingresá la presentación'],
    ['presentacion', 'x'.repeat(101), 'No puede superar los 100 caracteres'],
    ['categoria', '', 'Elegí una categoría'],
  ])('%s = %j da "%s"', (campo, valor, mensaje) => {
    const r = productoSchema.safeParse({ ...valido, [campo]: valor })
    expect(r.success).toBe(false)
    expect(r.error!.issues[0]).toMatchObject({ path: [campo], message: mensaje })
  })
})
