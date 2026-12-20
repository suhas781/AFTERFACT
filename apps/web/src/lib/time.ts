/** Display helpers that keep temporal dimensions distinct. */

export function formatUtc(value: string | null | undefined): string {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toISOString().replace('T', ' ').replace(/\.\d{3}Z$/, 'Z')
}

export function formatInterval(
  from: string | null | undefined,
  to: string | null | undefined,
): string {
  if (!from && !to) return '—'
  return `[${formatUtc(from)}, ${to ? formatUtc(to) : '∞'})`
}
