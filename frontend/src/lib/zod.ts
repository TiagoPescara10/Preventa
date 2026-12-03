import { z } from 'zod'

/**
 * Zod sin JIT: no prueba `new Function` para compilar validadores. La CSP de producción
 * (vercel.json) no permite eval, y esa prueba, aunque Zod la atrapa y sigue sin JIT, deja
 * una violación de CSP en la consola en cada carga. Se importa primero en main.tsx.
 */
z.config({ jitless: true })
