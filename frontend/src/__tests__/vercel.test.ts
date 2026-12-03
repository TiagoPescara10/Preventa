import { describe, expect, it } from 'vitest'

import vercel from '../../vercel.json'

/**
 * vercel.json (issue #94): el proxy de la API y los headers de seguridad. Un error acá no lo
 * detecta ningún otro test y en producción deja la app sin API o sin protección.
 */

interface Header {
  key: string
  value: string
}
interface VercelConfig {
  rewrites: { source: string; destination: string }[]
  headers: { source: string; headers: Header[] }[]
}

const config = vercel as VercelConfig

const headers = Object.fromEntries(
  config.headers.find((h) => h.source === '/(.*)')!.headers.map((h) => [h.key, h.value]),
)
const csp = Object.fromEntries(
  headers['Content-Security-Policy']!.split(';').map((d) => {
    const [nombre, ...valores] = d.trim().split(/\s+/)
    return [nombre, valores.join(' ')]
  }),
)

describe('vercel.json', () => {
  it('reenvía /api/* a la API en Render por https, antes del fallback de la SPA', () => {
    const [api, spa] = config.rewrites
    expect(api).toEqual({
      source: '/api/:path*',
      destination: expect.stringMatching(/^https:\/\/[^/]+\/api\/:path\*$/),
    })
    expect(spa).toEqual({ source: '/(.*)', destination: '/index.html' })
  })

  it('la CSP solo permite recursos y conexiones del propio origen', () => {
    expect(csp['default-src']).toBe("'self'")
    expect(csp['script-src']).toBe("'self'") // sin inline ni eval
    // La API va por el proxy: mismo origen, sin dominios de terceros.
    expect(csp['connect-src']).toBe("'self'")
    expect(csp['object-src']).toBe("'none'")
    expect(csp['frame-ancestors']).toBe("'none'")
    expect(csp['base-uri']).toBe("'self'")
    expect(csp['form-action']).toBe("'self'")
  })

  it('manda los demás headers de seguridad', () => {
    expect(headers['X-Frame-Options']).toBe('DENY')
    expect(headers['X-Content-Type-Options']).toBe('nosniff')
    expect(headers['Referrer-Policy']).toBe('strict-origin-when-cross-origin')
    expect(headers['Permissions-Policy']).toContain('camera=()')
    expect(headers['Strict-Transport-Security']).toMatch(/max-age=\d{8,}/)
  })
})
