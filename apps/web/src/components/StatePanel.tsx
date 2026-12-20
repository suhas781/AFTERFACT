export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <div
      role="status"
      className="rounded-lg border border-[color:var(--af-border)] bg-[color:var(--af-panel)] px-4 py-8 text-center text-[color:var(--af-muted)]"
    >
      {label}
    </div>
  )
}

export function EmptyState({
  title,
  detail,
}: {
  title: string
  detail: string
}) {
  return (
    <div className="rounded-lg border border-dashed border-[color:var(--af-border)] bg-[color:var(--af-panel)] px-4 py-10 text-center">
      <h2 className="text-base font-semibold text-[color:var(--af-text)]">{title}</h2>
      <p className="mt-2 text-sm text-[color:var(--af-muted)]">{detail}</p>
    </div>
  )
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div
      role="alert"
      className="rounded-lg border border-[color:var(--af-red)]/40 bg-[color:var(--af-red)]/10 px-4 py-6 text-[color:var(--af-red)]"
    >
      <p className="font-semibold">Request failed</p>
      <p className="mt-1 text-sm opacity-90">{message}</p>
    </div>
  )
}
