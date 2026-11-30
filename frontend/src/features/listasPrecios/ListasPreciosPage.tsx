import { useSearchParams } from 'react-router'

import { ListadoListas } from './ListadoListas'
import { PreciosDeLista } from './PreciosDeLista'

/**
 * Listas de precios (solo ADMIN). Sin `?lista=` muestra el listado de listas; con
 * `?lista=<id>` la tabla editable de precios de esa lista. Al estar en la URL, el botón
 * Atrás del navegador vuelve al listado (y avisa si hay cambios sin guardar).
 */
export function ListasPreciosPage() {
  const [params, setParams] = useSearchParams()
  const id = Number(params.get('lista'))

  if (Number.isInteger(id) && id > 0) {
    return <PreciosDeLista key={id} id={id} onVolver={() => setParams({})} />
  }
  return <ListadoListas onVerPrecios={(lista) => setParams({ lista: String(lista) })} />
}
