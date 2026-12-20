import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'

import { formatApiError } from '../api/client'
import { listImpactCases, postImpactCaseEvent } from '../api/endpoints'
import type { ImpactCaseDetail, ImpactCaseEventType } from '../api/types'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { EmptyState, ErrorState, LoadingState } from '../components/StatePanel'
import { StatusBadge, classificationTone } from '../components/StatusBadge'
import { formatUtc } from '../lib/time'

const ACTIONS: {
  eventType: ImpactCaseEventType
  label: string
  allowedFrom: string[]
}[] = [
  {
    eventType: 'review_started',
    label: 'Start review',
    allowedFrom: ['opened', 'reassessment_requested'],
  },
  {
    eventType: 'reassessment_requested',
    label: 'Request reassessment',
    allowedFrom: ['opened', 'review_started'],
  },
  {
    eventType: 'dismissed',
    label: 'Dismiss',
    allowedFrom: ['opened', 'review_started', 'reassessment_requested'],
  },
  {
    eventType: 'resolved',
    label: 'Resolve',
    allowedFrom: ['opened', 'review_started', 'reassessment_requested'],
  },
]

export function ImpactInboxPage() {
  const [classification, setClassification] = useState('')
  const [status, setStatus] = useState('')
  const [cases, setCases] = useState<ImpactCaseDetail[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState<{
    caseId: string
    eventType: ImpactCaseEventType
    label: string
  } | null>(null)
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const rows = await listImpactCases({
        classification: classification || undefined,
        status: status || undefined,
        limit: 100,
      })
      setCases(rows)
    } catch (err) {
      setError(formatApiError(err))
      setCases([])
    } finally {
      setLoading(false)
    }
  }, [classification, status])

  useEffect(() => {
    void load()
  }, [load])

  function onFilter(event: FormEvent) {
    event.preventDefault()
    void load()
  }

  async function confirmAction() {
    if (!pending) return
    setBusy(true)
    setActionError(null)
    try {
      const updated = await postImpactCaseEvent(pending.caseId, pending.eventType)
      setCases((prev) => prev.map((row) => (row.id === updated.id ? updated : row)))
      setPending(null)
    } catch (err) {
      setActionError(formatApiError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="space-y-5">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">Impact Inbox</h2>
        <p className="mt-1 max-w-3xl text-sm text-[color:var(--af-muted)]">
          Review change-impact cases. State changes require confirmation and only update after
          the API succeeds.
        </p>
      </div>

      <form
        onSubmit={onFilter}
        className="grid gap-3 rounded-lg border border-[color:var(--af-border)] bg-[color:var(--af-panel)] p-4 sm:grid-cols-3"
      >
        <label className="flex flex-col gap-1 text-xs uppercase tracking-wide text-[color:var(--af-muted)]">
          Classification
          <select
            value={classification}
            onChange={(e) => setClassification(e.target.value)}
            className="rounded border border-[color:var(--af-border)] bg-[color:var(--af-panel-2)] px-2 py-1.5 text-sm text-[color:var(--af-text)]"
          >
            <option value="">All</option>
            <option value="informational">informational</option>
            <option value="review_suggested">review_suggested</option>
            <option value="reassessment_required">reassessment_required</option>
            <option value="blocked_pending_verification">blocked_pending_verification</option>
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs uppercase tracking-wide text-[color:var(--af-muted)]">
          Status
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value)}
            className="rounded border border-[color:var(--af-border)] bg-[color:var(--af-panel-2)] px-2 py-1.5 text-sm text-[color:var(--af-text)]"
          >
            <option value="">All</option>
            <option value="opened">opened</option>
            <option value="review_started">review_started</option>
            <option value="reassessment_requested">reassessment_requested</option>
            <option value="dismissed">dismissed</option>
            <option value="resolved">resolved</option>
          </select>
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

      {actionError && <ErrorState message={actionError} />}
      {loading && <LoadingState label="Loading impact cases…" />}
      {!loading && error && <ErrorState message={error} />}
      {!loading && !error && cases.length === 0 && (
        <EmptyState
          title="Inbox empty"
          detail="No impact cases match the current filters."
        />
      )}

      {!loading && !error && cases.length > 0 && (
        <ul className="space-y-3">
          {cases.map((item) => (
            <li
              key={item.id}
              className="rounded-lg border border-[color:var(--af-border)] bg-[color:var(--af-panel)] p-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-2">
                    <StatusBadge
                      label={item.classification}
                      tone={classificationTone(item.classification)}
                    />
                    <StatusBadge label={item.status} tone="muted" />
                    <StatusBadge label={item.trigger_type} tone="teal" />
                  </div>
                  <p className="text-sm text-[color:var(--af-muted)]">
                    Case {item.id} · created {formatUtc(item.created_at)}
                  </p>
                  <p className="text-sm">
                    Related decision:{' '}
                    <Link
                      className="text-[color:var(--af-teal)] underline-offset-2 hover:underline"
                      to={`/decisions/${item.decision_record_id}`}
                    >
                      {item.decision_record_id}
                    </Link>
                  </p>
                </div>
              </div>

              <div className="mt-3">
                <h4 className="text-xs uppercase tracking-wide text-[color:var(--af-muted)]">
                  Reason codes
                </h4>
                <p className="mt-1 text-sm">
                  {item.reason_codes.length ? item.reason_codes.join(', ') : '—'}
                </p>
              </div>

              <div className="mt-3">
                <h4 className="text-xs uppercase tracking-wide text-[color:var(--af-muted)]">
                  Dependency path
                </h4>
                <pre className="mt-1 max-h-40 overflow-auto rounded border border-[color:var(--af-border)] bg-[color:var(--af-navy)] p-2 text-xs">
                  {JSON.stringify(item.dependency_path, null, 2)}
                </pre>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                {ACTIONS.filter((action) => action.allowedFrom.includes(item.status)).map(
                  (action) => (
                    <button
                      key={action.eventType}
                      type="button"
                      className="rounded border border-[color:var(--af-border)] px-3 py-1.5 text-sm hover:border-[color:var(--af-teal)]/50"
                      onClick={() =>
                        setPending({
                          caseId: item.id,
                          eventType: action.eventType,
                          label: action.label,
                        })
                      }
                    >
                      {action.label}
                    </button>
                  ),
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      <ConfirmDialog
        open={pending !== null}
        title={pending?.label ?? 'Confirm'}
        body="This appends an impact-case event. The inbox updates only after the API confirms success."
        confirmLabel={pending?.label ?? 'Confirm'}
        busy={busy}
        onCancel={() => {
          if (!busy) setPending(null)
        }}
        onConfirm={() => void confirmAction()}
      />
    </section>
  )
}
