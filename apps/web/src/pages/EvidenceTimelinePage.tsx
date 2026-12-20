import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { formatApiError } from '../api/client'
import { fetchTimeline } from '../api/endpoints'
import type { TimelineEvent } from '../api/types'
import { EmptyState, ErrorState, LoadingState } from '../components/StatePanel'
import { StatusBadge } from '../components/StatusBadge'
import { TEMPORAL_LABELS, formatInterval, formatUtc } from '../lib/time'

function eventTone(type: string): 'teal' | 'amber' | 'red' | 'green' | 'muted' {
  if (type.includes('impact') || type.includes('correction')) return 'amber'
  if (type.includes('decision')) return 'teal'
  if (type.includes('claim')) return 'green'
  return 'muted'
}

export function EvidenceTimelinePage() {
  const [subject, setSubject] = useState('')
  const [recordedFrom, setRecordedFrom] = useState('')
  const [recordedTo, setRecordedTo] = useState('')
  const [events, setEvents] = useState<TimelineEvent[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchTimeline({
        subject: subject.trim() || undefined,
        recordedFrom: recordedFrom ? new Date(recordedFrom).toISOString() : undefined,
        recordedTo: recordedTo ? new Date(recordedTo).toISOString() : undefined,
      })
      setEvents(data.events)
      setTotal(data.total)
    } catch (err) {
      setError(formatApiError(err))
      setEvents([])
      setTotal(0)
    } finally {
      setLoading(false)
    }
  }, [subject, recordedFrom, recordedTo])

  useEffect(() => {
    void load()
  }, [load])

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    void load()
  }

  return (
    <section className="space-y-5">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">Evidence Timeline</h2>
        <p className="mt-1 max-w-3xl text-sm text-[color:var(--af-muted)]">
          Chronological investigation events. Valid time, recorded time, received time and
          decision time are shown as separate fields — received time is never treated as
          effective time.
        </p>
      </div>

      <form
        onSubmit={onSubmit}
        className="grid gap-3 rounded-lg border border-[color:var(--af-border)] bg-[color:var(--af-panel)] p-4 sm:grid-cols-4"
      >
        <label className="flex flex-col gap-1 text-xs uppercase tracking-wide text-[color:var(--af-muted)]">
          Subject filter
          <input
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            className="rounded border border-[color:var(--af-border)] bg-[color:var(--af-panel-2)] px-2 py-1.5 text-sm text-[color:var(--af-text)]"
            placeholder="supplier:…"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs uppercase tracking-wide text-[color:var(--af-muted)]">
          Recorded from
          <input
            type="datetime-local"
            value={recordedFrom}
            onChange={(e) => setRecordedFrom(e.target.value)}
            className="rounded border border-[color:var(--af-border)] bg-[color:var(--af-panel-2)] px-2 py-1.5 text-sm text-[color:var(--af-text)]"
          />
        </label>
        <label className="flex flex-col gap-1 text-xs uppercase tracking-wide text-[color:var(--af-muted)]">
          Recorded to
          <input
            type="datetime-local"
            value={recordedTo}
            onChange={(e) => setRecordedTo(e.target.value)}
            className="rounded border border-[color:var(--af-border)] bg-[color:var(--af-panel-2)] px-2 py-1.5 text-sm text-[color:var(--af-text)]"
          />
        </label>
        <div className="flex items-end">
          <button
            type="submit"
            className="w-full rounded bg-[color:var(--af-teal)] px-3 py-2 text-sm font-medium text-[color:var(--af-navy)]"
          >
            Apply filters
          </button>
        </div>
      </form>

      {loading && <LoadingState label="Loading timeline…" />}
      {!loading && error && <ErrorState message={error} />}
      {!loading && !error && events.length === 0 && (
        <EmptyState
          title="No timeline events"
          detail="Register sources, assertions, decisions or impact cases in the API to populate this view."
        />
      )}

      {!loading && !error && events.length > 0 && (
        <div className="space-y-3">
          <p className="text-xs text-[color:var(--af-muted)]">
            Showing {events.length} of {total} events (newest recorded first)
          </p>
          <ol className="space-y-3">
            {events.map((item) => (
              <li
                key={item.id}
                className="rounded-lg border border-[color:var(--af-border)] bg-[color:var(--af-panel)] p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge label={item.event_type} tone={eventTone(item.event_type)} />
                      <h3 className="text-base font-medium">{item.title}</h3>
                    </div>
                    {item.subject_key && (
                      <p className="mt-1 text-sm text-[color:var(--af-muted)]">
                        Subject: {item.subject_key}
                      </p>
                    )}
                  </div>
                  {item.related_decision_id && (
                    <Link
                      to={`/decisions/${item.related_decision_id}`}
                      className="rounded border border-[color:var(--af-teal)]/40 px-2 py-1 text-xs text-[color:var(--af-teal)] hover:bg-[color:var(--af-teal)]/10"
                    >
                      Open decision
                    </Link>
                  )}
                </div>
                <dl className="mt-3 grid gap-2 text-xs sm:grid-cols-2 lg:grid-cols-4">
                  <div>
                    <dt className="uppercase tracking-wide text-[color:var(--af-muted)]">
                      {TEMPORAL_LABELS.recorded}
                    </dt>
                    <dd className="mt-0.5 font-mono">{formatUtc(item.recorded_at)}</dd>
                  </div>
                  <div>
                    <dt className="uppercase tracking-wide text-[color:var(--af-muted)]">
                      {TEMPORAL_LABELS.valid}
                    </dt>
                    <dd className="mt-0.5 font-mono">
                      {formatInterval(item.valid_from, item.valid_to)}
                    </dd>
                  </div>
                  <div>
                    <dt className="uppercase tracking-wide text-[color:var(--af-muted)]">
                      {TEMPORAL_LABELS.decision}
                    </dt>
                    <dd className="mt-0.5 font-mono">{formatUtc(item.decision_at)}</dd>
                  </div>
                  <div>
                    <dt className="uppercase tracking-wide text-[color:var(--af-muted)]">
                      {TEMPORAL_LABELS.received}
                    </dt>
                    <dd className="mt-0.5 font-mono">{formatUtc(item.received_at)}</dd>
                  </div>
                </dl>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  )
}
