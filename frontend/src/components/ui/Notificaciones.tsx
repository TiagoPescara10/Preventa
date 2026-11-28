import { Toaster } from 'sonner'

/** Contenedor de toasts. Renderizalo una sola vez en la raíz de la app. */
export function Notificaciones() {
  return <Toaster position="top-right" richColors closeButton />
}
