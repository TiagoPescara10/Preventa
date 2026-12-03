import { type ComponentType, lazy, type LazyExoticComponent } from 'react'

/**
 * Una pantalla que se descarga recién cuando se entra a su ruta (React.lazy), así el
 * bundle inicial no trae todas las pantallas de los tres roles. `cargar` hace el
 * `import()` del módulo y devuelve el componente (las pantallas usan exports con nombre,
 * no default): `diferida(() => import('./X').then((m) => m.X))`.
 *
 * El `<Suspense>` que muestra el estado de carga está en LayoutPrivado.
 */
export function diferida<P extends object>(
  cargar: () => Promise<ComponentType<P>>,
): LazyExoticComponent<ComponentType<P>> {
  return lazy(async () => ({ default: await cargar() }))
}
