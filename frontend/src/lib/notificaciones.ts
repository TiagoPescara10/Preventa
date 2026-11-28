import { toast } from 'sonner'

import { type ErrorTraducido, traducirError } from './errores'

/**
 * Toasts de éxito, error y advertencia.
 * Renderizá <Notificaciones /> una sola vez en la raíz de la app.
 */
export const notificar = {
  exito: (mensaje: string, descripcion?: string) =>
    toast.success(mensaje, { description: descripcion }),

  advertencia: (mensaje: string, descripcion?: string) =>
    toast.warning(mensaje, { description: descripcion }),

  /**
   * Muestra un toast de error. Acepta un error crudo (se traduce) o un mensaje.
   * El mismo mensaje nunca se apila: reutiliza el id del toast.
   */
  error: (error: unknown) => {
    const traducido: ErrorTraducido =
      typeof error === 'string' ? { mensaje: error, status: null } : traducirError(error)
    const campos = traducido.campos ? Object.values(traducido.campos).flat() : []
    const descripcion = campos.length ? campos.slice(0, 3).join(' ') : traducido.codigo
    return toast.error(traducido.mensaje, { id: traducido.mensaje, description: descripcion })
  },
}
