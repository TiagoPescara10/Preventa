import { AxiosError, AxiosHeaders, type InternalAxiosRequestConfig } from 'axios'
import { describe, expect, it } from 'vitest'

import { MENSAJES, traducirError } from '../errores'

const config = { headers: new AxiosHeaders() } as InternalAxiosRequestConfig

function errorHttp(status: number, data?: unknown) {
  return new AxiosError(`HTTP ${status}`, AxiosError.ERR_BAD_REQUEST, config, null, {
    status,
    data,
    statusText: String(status),
    headers: new AxiosHeaders(),
    config,
  })
}

describe('traducirError', () => {
  describe('400', () => {
    it('devuelve los errores por campo', () => {
      const error = errorHttp(400, {
        email: ['Ya existe un usuario con este email.'],
        password: ['La contraseña es muy corta.', 'La contraseña es muy común.'],
      })

      expect(traducirError(error)).toEqual({
        mensaje: MENSAJES.datosInvalidos,
        status: 400,
        campos: {
          email: ['Ya existe un usuario con este email.'],
          password: ['La contraseña es muy corta.', 'La contraseña es muy común.'],
        },
      })
    })

    it('usa non_field_errors como mensaje principal', () => {
      const error = errorHttp(400, {
        non_field_errors: ['El pedido no tiene ítems.'],
        cantidad: ['Debe ser mayor a 0.'],
      })

      expect(traducirError(error)).toMatchObject({
        mensaje: 'El pedido no tiene ítems.',
        campos: { cantidad: ['Debe ser mayor a 0.'] },
      })
    })

    it('aplana errores anidados (ítems de un pedido)', () => {
      const error = errorHttp(400, {
        items: [{}, { cantidad: ['Asegúrese de que este valor es menor o igual a 999.'] }],
      })

      expect(traducirError(error).campos).toEqual({
        items: ['Asegúrese de que este valor es menor o igual a 999.'],
      })
    })

    it('reconoce una regla de negocio con codigo y detalle', () => {
      const error = errorHttp(400, {
        codigo: 'RN-01',
        detalle: 'El pedido no llega al mínimo de la zona. Faltan $1,00.',
      })

      expect(traducirError(error)).toEqual({
        mensaje: 'El pedido no llega al mínimo de la zona. Faltan $1,00.',
        status: 400,
        codigo: 'RN-01',
      })
    })

    it('un error de un renglón del pedido trae el id del producto en item', () => {
      const error = errorHttp(400, {
        codigo: 'RN-06',
        detalle: 'Solo podés pedir hasta 2 bultos de Aceite.',
        item: 42,
      })

      expect(traducirError(error)).toEqual({
        mensaje: 'Solo podés pedir hasta 2 bultos de Aceite.',
        status: 400,
        codigo: 'RN-06',
        item: 42,
      })
    })

    it('ignora un item que no es un número', () => {
      const error = errorHttp(400, { codigo: 'RN-06', detalle: 'Sin stock.', item: 'yerba' })

      expect(traducirError(error)).not.toHaveProperty('item')
    })
  })

  it('409 devuelve el detalle y el codigo de la regla', () => {
    const error = errorHttp(409, {
      codigo: 'RN-04',
      detalle: 'Ya tenés el pedido A-1042 para esa fecha.',
    })

    expect(traducirError(error)).toEqual({
      mensaje: 'Ya tenés el pedido A-1042 para esa fecha.',
      status: 409,
      codigo: 'RN-04',
    })
  })

  it('409 sin codigo usa un mensaje generico', () => {
    expect(traducirError(errorHttp(409, {}))).toEqual({
      mensaje: MENSAJES.conflicto,
      status: 409,
    })
  })

  it('429 usa el detail del backend (cuánto esperar) o un mensaje genérico', () => {
    const detalle = 'Demasiados intentos de inicio de sesión. Probá de nuevo en 12 minutos.'
    expect(traducirError(errorHttp(429, { detail: detalle }))).toEqual({
      mensaje: detalle,
      status: 429,
    })
    expect(traducirError(errorHttp(429)).mensaje).toBe(MENSAJES.demasiadosIntentos)
  })

  it('401 usa el detail del backend o el mensaje de sesion expirada', () => {
    expect(traducirError(errorHttp(401, { detail: 'Credenciales inválidas.' })).mensaje).toBe(
      'Credenciales inválidas.',
    )
    expect(traducirError(errorHttp(401)).mensaje).toBe(MENSAJES.noAutenticado)
  })

  it('403 de regla de negocio usa el detalle y el codigo', () => {
    const detalle =
      'Tu comercio Doña Rosa está inactivo: no podés ver el catálogo ni hacer pedidos.'
    expect(traducirError(errorHttp(403, { codigo: 'RN-09', detalle }))).toEqual({
      mensaje: detalle,
      status: 403,
      codigo: 'RN-09',
    })
  })

  it('403 usa el detail del backend o un mensaje generico', () => {
    expect(traducirError(errorHttp(403, { detail: 'El cliente está inactivo.' }))).toEqual({
      mensaje: 'El cliente está inactivo.',
      status: 403,
    })
    expect(traducirError(errorHttp(403)).mensaje).toBe(MENSAJES.sinPermiso)
  })

  it('404 nunca revela el detalle del backend', () => {
    expect(traducirError(errorHttp(404, { detail: 'No encontrado.' }))).toEqual({
      mensaje: MENSAJES.noEncontrado,
      status: 404,
    })
  })

  it('500 muestra un mensaje generico aunque venga HTML', () => {
    expect(traducirError(errorHttp(500, '<html>Server Error</html>'))).toEqual({
      mensaje: MENSAJES.servidor,
      status: 500,
    })
    expect(traducirError(errorHttp(503)).status).toBe(503)
  })

  it('error de red (sin respuesta)', () => {
    const error = new AxiosError('Network Error', AxiosError.ERR_NETWORK, config)

    expect(traducirError(error)).toEqual({ mensaje: MENSAJES.red, status: null })
  })

  it('timeout', () => {
    const error = new AxiosError('timeout', AxiosError.ECONNABORTED, config)

    expect(traducirError(error).mensaje).toBe(MENSAJES.timeout)
  })

  it('un error que no viene de axios', () => {
    expect(traducirError(new Error('boom'))).toEqual({
      mensaje: MENSAJES.inesperado,
      status: null,
    })
  })
})
