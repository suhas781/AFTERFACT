/** Display helpers that keep temporal dimensions distinct. All values shown in UTC. */

export function formatUtc(value: string | null | undefined): string {
  if (!value) return '— (UTC)'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return `${value} (unparsed)`
  // Explicit UTC marker — never convert to local wall clock for investigation work.
  return `${date.toISOString().replace('T', ' ').replace(/\.\d{3}Z$/, '')} UTC`
}

export function formatInterval(
  from: string | null | undefined,
  to: string | null | undefined,
): string {
  if (!from && !to) return '— (UTC)'
  return `[${formatUtc(from)}, ${to ? formatUtc(to) : '∞'})`
}

/** Explicit temporal dimension labels for UI copy. */
export const TEMPORAL_LABELS = {
  recorded: 'Recorded time (UTC)',
  valid: 'Valid time (UTC)',
  decision: 'Decision time (UTC)',
  received: 'Source received time (UTC)',
  known: 'Known-as-of (UTC)',
} as const
