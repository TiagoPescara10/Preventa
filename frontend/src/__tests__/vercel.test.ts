/// <reference types="node" />
// Este test lee archivos de configuración del build, así que usa las APIs de Node.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { parseEnv } from 'node:util'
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

/**
 * Aplica un rewrite como Vercel cuando el source es una ruta fija seguida de grupos regex
 * sin nombre, como "/api/(.*)": cada grupo se copia en $1, $2... del destination. Si la
 * ruta no matchea, devuelve null. No cubre parámetros con nombre (:path*): por eso el
 * primer test exige el source con grupo.
 */
function aplicarRewrite(regla: { source: string; destination: string }, ruta: string) {
  const match = new RegExp(`^${regla.source}$`).exec(ruta)
  if (!match) return null
  return regla.destination.replace(/\$(\d+)/g, (_, n: string) => match[Number(n)] ?? '')
}

/** Índice de la primera regla que matchea la ruta: Vercel aplica solo esa. */
function primeraRegla(ruta: string) {
  return config.rewrites.findIndex((regla) => aplicarRewrite(regla, ruta) !== null)
}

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
    // Con "/api/:path*" Vercel no matchea las URLs con barra final (todas las de DRF): caían
    // en el fallback de la SPA y un POST al login daba 405 con index.html.
    expect(api).toEqual({
      source: '/api/(.*)',
      destination: expect.stringMatching(/^https:\/\/[^/]+\/api\/\$1$/),
    })
    expect(spa).toEqual({ source: '/(.*)', destination: '/index.html' })
  })

  it('manda /api/v1/auth/login/ a Render conservando la barra final', () => {
    const ruta = '/api/v1/auth/login/'
    const indice = primeraRegla(ruta)
    expect(indice).toBe(0)
    expect(aplicarRewrite(config.rewrites[indice]!, ruta)).toBe(
      'https://preventa-api.onrender.com/api/v1/auth/login/',
    )
    // La regla de la SPA también matchea /api/...: tiene que ir después para no ganarle.
    const spa = config.rewrites.findIndex((r) => r.destination === '/index.html')
    expect(spa).toBeGreaterThan(indice)
  })

  it('las rutas de la app siguen yendo al fallback de la SPA', () => {
    const indice = primeraRegla('/pedidos/42')
    expect(config.rewrites[indice]!.destination).toBe('/index.html')
  })

  it('el proxy apunta a un servicio de Render, sin barra final ni ruta de más', () => {
    // La URL de Render se carga a mano (Vercel no admite variables en los rewrites): ver
    // docs/deploy.md. Este test frena un pegado con barra final, sin https o sin /api.
    const destino = new URL(config.rewrites[0]!.destination.replace('$1', 'x'))
    expect(destino.protocol).toBe('https:')
    expect(destino.hostname).toMatch(/^[a-z0-9-]+\.onrender\.com$/)
    expect(destino.pathname).toBe('/api/x')
  })

  it('el build de producción llama a la API por el proxy, en el mismo origen', () => {
    // .env.production lo lee `npm run build` (Vercel) y le gana a un .env.local. Una URL
    // absoluta saltearía el proxy: la cookie del refresh dejaría de ser del mismo sitio y
    // la CSP la bloquearía.
    const env = parseEnv(readFileSync(resolve(process.cwd(), '.env.production'), 'utf8'))
    expect(env.VITE_API_URL).toBe('/api/v1')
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
