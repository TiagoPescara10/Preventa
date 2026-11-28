/** Placeholder de una sección que todavía no está implementada. */
export function Proximamente({ titulo }: { titulo: string }) {
  return (
    <section className="p-4 sm:p-6">
      <h1 className="text-2xl font-semibold text-slate-900">{titulo}</h1>
      <p className="mt-2 text-slate-600">Próximamente.</p>
    </section>
  )
}
