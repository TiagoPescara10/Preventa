import { useEffect, useState } from 'react'

/** Devuelve `valor` recién cuando dejó de cambiar durante `demoraMs`. */
export function useDebounce<T>(valor: T, demoraMs = 300): T {
  const [demorado, setDemorado] = useState(valor)

  useEffect(() => {
    const id = setTimeout(() => setDemorado(valor), demoraMs)
    return () => clearTimeout(id)
  }, [valor, demoraMs])

  return demorado
}
