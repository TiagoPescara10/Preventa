import axe from 'axe-core'
import { expect } from 'vitest'

/**
 * Corre axe-core sobre lo renderizado y falla con un resumen legible de cada violación
 * (regla, impacto y los elementos afectados).
 *
 * Mismas reglas que el recorrido con Playwright (WCAG 2.0/2.1/2.2 A y AA y buenas
 * prácticas), salvo dos que en jsdom no tienen sentido:
 * - `color-contrast`: jsdom no calcula colores ni estilos de Tailwind. El contraste se
 *   mide en el navegador real (ver docs/accesibilidad.md).
 * - `region`: un componente suelto no está dentro de los landmarks de la app.
 */
export async function esperarSinViolaciones(contenedor: Element = document.body) {
  const resultado = await axe.run(contenedor, {
    runOnly: {
      type: 'tag',
      values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'],
    },
    rules: { 'color-contrast': { enabled: false }, region: { enabled: false } },
  })
  const resumen = resultado.violations.map(
    (v) =>
      `${v.id} (${v.impact}): ${v.help}\n` +
      v.nodes.map((n) => `  - ${n.html}\n    ${n.failureSummary ?? ''}`).join('\n'),
  )
  expect(resumen, 'violaciones de accesibilidad (axe-core)').toEqual([])
}
