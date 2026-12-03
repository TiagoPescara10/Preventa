import { z } from 'zod'
import { describe, expect, it } from 'vitest'

import '../zod'

describe('configuración de Zod', () => {
  it('corre sin JIT: no usa eval, que la CSP de producción bloquea', () => {
    expect(z.config().jitless).toBe(true)
  })
})
