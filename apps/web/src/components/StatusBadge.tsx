type Tone = 'teal' | 'amber' | 'red' | 'green' | 'muted'

const TONE_CLASS: Record<Tone, string> = {
  teal: 'border-[color:var(--af-teal)]/40 text-[color:var(--af-teal)] bg-[color:var(--af-teal)]/10',
  amber:
    'border-[color:var(--af-amber)]/40 text-[color:var(--af-amber)] bg-[color:var(--af-amber)]/10',
  red: 'border-[color:var(--af-red)]/40 text-[color:var(--af-red)] bg-[color:var(--af-red)]/10',
  green:
    'border-[color:var(--af-green)]/40 text-[color:var(--af-green)] bg-[color:var(--af-green)]/10',
  muted: 'border-[color:var(--af-border)] text-[color:var(--af-muted)] bg-transparent',
}

export function StatusBadge({
  label,
  tone = 'muted',
}: {
  label: string
  tone?: Tone
}) {
  return (
    <span
      className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium tracking-wide ${TONE_CLASS[tone]}`}
    >
      {label}
    </span>
  )
}

export function classificationTone(classification: string): Tone {
  if (classification.includes('reassessment') || classification.includes('blocked')) return 'red'
  if (classification.includes('review')) return 'amber'
  if (classification === 'informational') return 'teal'
  if (classification === 'unaffected') return 'green'
  return 'muted'
}

export function outcomeTone(outcome: string): Tone {
  // OpenAPI DecisionOutcome: PASS | FAIL | INSUFFICIENT_EVIDENCE | REVIEW_REQUIRED
  if (outcome === 'PASS') return 'green'
  if (outcome === 'REVIEW_REQUIRED' || outcome === 'INSUFFICIENT_EVIDENCE') return 'amber'
  if (outcome === 'FAIL') return 'red'
  return 'teal'
}
