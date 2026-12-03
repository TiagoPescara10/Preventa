/// <reference types="node" />
// Este test lee los archivos del logo y de index.html, así que usa las APIs de Node.
import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

/**
 * Logo y favicon de Preventa (issue #148). Ver docs/marca.md.
 */

const raiz = process.cwd()
const leer = (ruta: string) => readFileSync(resolve(raiz, ruta), 'utf8')

const LOGOS = [
  'src/assets/marca/preventa-logo.svg',
  'src/assets/marca/preventa-logo-horizontal.svg',
  'src/assets/marca/preventa-icono.svg',
  'public/favicon.svg',
]

describe('archivos del logo', () => {
  it.each(LOGOS)('%s es un SVG autocontenido', (ruta) => {
    const svg = leer(ruta)
    expect(svg).toMatch(/^<svg [^>]*viewBox="[\d. ]+"/)
    expect(svg).toContain('<title')
    // El texto va convertido a trazos: no depende de las fuentes instaladas.
    expect(svg).not.toMatch(/<text[\s>]/)
    // Nada externo ni ejecutable: la CSP solo permite recursos del propio origen.
    expect(svg).not.toMatch(/<script|<image|<foreignObject|href="http|url\(http|@import/i)
  })

  it('usa la paleta de la familia de productos de PB DevHouse', () => {
    const svg = leer('src/assets/marca/preventa-logo.svg').toLowerCase()
    for (const color of ['#12294b', '#1a6f87', '#d4b064']) expect(svg).toContain(color)
  })
})

describe('favicon', () => {
  const html = leer('index.html')

  it('index.html declara el SVG, el PNG de respaldo y el ícono de iOS', () => {
    expect(html).toContain('<link rel="icon" type="image/svg+xml" href="/favicon.svg" />')
    expect(html).toContain(
      '<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32.png" />',
    )
    expect(html).toContain('<link rel="apple-touch-icon" href="/apple-touch-icon.png" />')
  })

  it.each(['favicon.svg', 'favicon-32.png', 'apple-touch-icon.png'])(
    'public/%s existe',
    (archivo) => {
      expect(existsSync(resolve(raiz, 'public', archivo))).toBe(true)
    },
  )

  it('los PNG son PNG de verdad y con el tamaño declarado', () => {
    for (const [archivo, lado] of [
      ['favicon-32.png', 32],
      ['apple-touch-icon.png', 180],
    ] as const) {
      const png = readFileSync(resolve(raiz, 'public', archivo))
      expect(png.subarray(1, 4).toString()).toBe('PNG')
      // Ancho y alto en el encabezado IHDR (bytes 16 a 23).
      expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([lado, lado])
    }
  })
})
