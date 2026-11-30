/** Stock disponible; en 0 se marca "Sin stock" para que se vea de un vistazo. */
export function EstadoStock({ stock }: { stock: number }) {
  if (stock === 0) {
    return (
      <span className="inline-flex items-center rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium whitespace-nowrap text-amber-800 ring-1 ring-amber-200">
        Sin stock
      </span>
    )
  }
  return <span className="tabular-nums">{stock.toLocaleString('es-AR')}</span>
}
