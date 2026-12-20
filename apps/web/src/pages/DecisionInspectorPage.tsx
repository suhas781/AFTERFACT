import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { formatApiError } from '../api/client'
import {
  getDecision,
  listDecisions,
  reconstructDecision,
  replayDecision,
} from '../api/endpoints'
import type {
  DecisionDetail,
  DecisionSummary,
  ReconstructionResponse,
  ReplayResponse,
} from '../api/types'
import { EmptyState, ErrorState, LoadingState } from '../components/StatePanel'
import { StatusBadge, outcomeTone } from '../components/StatusBadge'
import { TEMPORAL_LABELS, formatUtc } from '../lib/time'

export function DecisionInspectorPage() {
  const { decisionId } = useParams()
  const navigate = useNavigate()
  const [summaries, setSummaries] = useState<DecisionSummary[]>([])
  const [decision, setDecision] = useState<DecisionDetail | null>(null)
  const [reconstruction, setReconstruction] = useState<ReconstructionResponse | null>(null)
  const [replay, setReplay] = useState<ReplayResponse | null>(null)
  const [loadingList, setLoadingList] = useState(true)
  const [loadingDetail, setLoadingDetail] = useState(false)
  const [busyAction, setBusyAction] = useState<'reconstruct' | 'replay' | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    ;(async () => {
      setLoadingList(true)
      try {
        const rows = await listDecisions()
        if (!cancelled) {
          setSummaries(rows)
          setError(null)
        }
      } catch (err) {
        if (!cancelled) setError(formatApiError(err))
      } finally {
        if (!cancelled) setLoadingList(false)
      }
    })()
    return () => {
      cancelled = true
    }
  }, [])

  const loadDetail = useCallback(async (id: string) => {
    setLoadingDetail(true)
    setActionError(null)
    setReconstruction(null)
    setReplay(null)
    try {
      const detail = await getDecision(id)
      setDecision(detail)
      setError(null)
    } catch (err) {
      setDecision(null)
      setError(formatApiError(err))
    } finally {
      setLoadingDetail(false)
    }
  }, [])

  useEffect(() => {
    if (decisionId) {
      void loadDetail(decisionId)
    } else {
      setDecision(null)
    }
  }, [decisionId, loadDetail])

  async function onReconstruct() {
    if (!decisionId) return
    setBusyAction('reconstruct')
    setActionError(null)
    try {
      const result = await reconstructDecision(decisionId)
      setReconstruction(result)
    } catch (err) {
      setActionError(formatApiError(err))
    } finally {
      setBusyAction(null)
    }
  }

  async function onReplay() {
    if (!decisionId) return
    setBusyAction('replay')
    setActionError(null)
    try {
      const result = await replayDecision(decisionId)
      setReplay(result)
    } catch (err) {
      setActionError(formatApiError(err))
    } finally {
      setBusyAction(null)
    }
  }

  return (
    <section className="space-y-5">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">Decision Inspector</h2>
        <p className="mt-1 max-w-3xl text-sm text-[color:var(--af-muted)]">
          Original decisions are immutable. Reconstruction reads the pinned snapshot;
          replay evaluates rules again without rewriting history.
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-[280px_minmax(0,1fr)]">
        <aside className="rounded-lg border border-[color:var(--af-border)] bg-[color:var(--af-panel)] p-3">
          <h3 className="text-xs uppercase tracking-wide text-[color:var(--af-muted)]">
            Decisions
          </h3>
          {loadingList && <p className="mt-3 text-sm text-[color:var(--af-muted)]">Loading…</p>}
          {!loadingList && summaries.length === 0 && (
            <p className="mt-3 text-sm text-[color:var(--af-muted)]">No decisions yet.</p>
          )}
          <ul className="mt-3 space-y-1">
            {summaries.map((row) => (
              <li key={row.id}>
                <button
                  type="button"
                  onClick={() => navigate(`/decisions/${row.id}`)}
                  className={`w-full rounded border px-2 py-2 text-left text-sm ${
                    decisionId === row.id
                      ? 'border-[color:var(--af-teal)] bg-[color:var(--af-teal)]/10'
                      : 'border-transparent hover:border-[color:var(--af-border)] hover:bg-[color:var(--af-panel-2)]'
                  }`}
                >
                  <span className="block font-medium">{row.decision_key}</span>
                  <span className="block text-xs text-[color:var(--af-muted)]">
                    {row.subject_key}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </aside>

        <div className="space-y-4">
          {!decisionId && (
            <EmptyState
              title="Select a decision"
              detail="Choose a decision from the list, or open one from the Evidence Timeline."
            />
          )}
          {decisionId && loadingDetail && <LoadingState label="Loading decision…" />}
          {decisionId && !loadingDetail && error && <ErrorState message={error} />}

          {decision && !loadingDetail && (
            <>
              <article className="rounded-lg border border-[color:var(--af-border)] bg-[color:var(--af-panel)] p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="text-lg font-semibold">{decision.decision_key}</h3>
                  <StatusBadge label={decision.outcome} tone={outcomeTone(decision.outcome)} />
                </div>
                <dl className="mt-4 grid gap-3 text-sm sm:grid-cols-2">
                  <div>
                    <dt className="text-xs uppercase text-[color:var(--af-muted)]">Subject</dt>
                    <dd>{decision.subject_key}</dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase text-[color:var(--af-muted)]">Policy version</dt>
                    <dd className="font-mono text-xs">{decision.policy_version_id}</dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase text-[color:var(--af-muted)]">
                      {TEMPORAL_LABELS.valid}
                    </dt>
                    <dd className="font-mono text-xs">{formatUtc(decision.valid_at)}</dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase text-[color:var(--af-muted)]">
                      {TEMPORAL_LABELS.known}
                    </dt>
                    <dd className="font-mono text-xs">{formatUtc(decision.known_at)}</dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase text-[color:var(--af-muted)]">
                      {TEMPORAL_LABELS.decision}
                    </dt>
                    <dd className="font-mono text-xs">{formatUtc(decision.decided_at)}</dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase text-[color:var(--af-muted)]">
                      {TEMPORAL_LABELS.recorded}
                    </dt>
                    <dd className="font-mono text-xs">{formatUtc(decision.recorded_at)}</dd>
                  </div>
                  <div className="sm:col-span-2">
                    <dt className="text-xs uppercase text-[color:var(--af-muted)]">
                      Snapshot integrity hash
                    </dt>
                    <dd className="break-all font-mono text-xs">{decision.snapshot_sha256}</dd>
                  </div>
                </dl>

                <h4 className="mt-5 text-sm font-semibold">Evidence references</h4>
                <ul className="mt-2 space-y-2">
                  {decision.evidence.map((ev) => (
                    <li
                      key={`${ev.assertion_id}-${ev.evidence_role}`}
                      className="rounded border border-[color:var(--af-border)] bg-[color:var(--af-panel-2)] px-3 py-2 text-xs"
                    >
                      <div className="flex flex-wrap gap-2">
                        <StatusBadge label={ev.evidence_role} tone="teal" />
                        <span className="font-mono">{ev.predicate ?? '—'}</span>
                      </div>
                      <p className="mt-1 text-[color:var(--af-muted)]">
                        assertion {ev.assertion_id} · source version {ev.source_version_id}
                      </p>
                    </li>
                  ))}
                </ul>

                <h4 className="mt-5 text-sm font-semibold">Original rule evaluation</h4>
                <pre className="mt-2 max-h-64 overflow-auto rounded border border-[color:var(--af-border)] bg-[color:var(--af-navy)] p-3 text-xs">
                  {JSON.stringify(decision.rule_results, null, 2)}
                </pre>
              </article>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void onReconstruct()}
                  disabled={busyAction !== null}
                  className="rounded border border-[color:var(--af-teal)]/50 px-3 py-1.5 text-sm text-[color:var(--af-teal)] disabled:opacity-50"
                >
                  {busyAction === 'reconstruct' ? 'Reconstructing…' : 'Historical reconstruction'}
                </button>
                <button
                  type="button"
                  onClick={() => void onReplay()}
                  disabled={busyAction !== null}
                  className="rounded border border-[color:var(--af-amber)]/50 px-3 py-1.5 text-sm text-[color:var(--af-amber)] disabled:opacity-50"
                >
                  {busyAction === 'replay' ? 'Replaying…' : 'Deterministic replay'}
                </button>
                <Link
                  to="/impact"
                  className="rounded border border-[color:var(--af-border)] px-3 py-1.5 text-sm text-[color:var(--af-muted)]"
                >
                  Open Impact Inbox
                </Link>
              </div>

              {actionError && <ErrorState message={actionError} />}

              {reconstruction && (
                <article className="rounded-lg border border-[color:var(--af-teal)]/30 bg-[color:var(--af-panel)] p-4">
                  <h4 className="font-semibold text-[color:var(--af-teal)]">
                    Reconstructed context
                  </h4>
                  <p className="mt-1 text-sm text-[color:var(--af-muted)]">{reconstruction.note}</p>
                  <p className="mt-2 text-xs">
                    Integrity:{' '}
                    <StatusBadge
                      label={reconstruction.integrity_ok ? 'verified' : 'mismatch'}
                      tone={reconstruction.integrity_ok ? 'green' : 'red'}
                    />
                  </p>
                  <p className="mt-2 break-all font-mono text-xs text-[color:var(--af-muted)]">
                    stored {reconstruction.stored_snapshot_sha256}
                    <br />
                    recomputed {reconstruction.recomputed_snapshot_sha256}
                  </p>
                </article>
              )}

              {replay && (
                <article className="rounded-lg border border-[color:var(--af-amber)]/30 bg-[color:var(--af-panel)] p-4">
                  <h4 className="font-semibold text-[color:var(--af-amber)]">Replay result</h4>
                  <p className="mt-1 text-sm text-[color:var(--af-muted)]">
                    Original decision preserved:{' '}
                    {replay.original_decision_preserved ? 'yes' : 'no'}
                  </p>
                  <dl className="mt-3 grid gap-2 text-sm sm:grid-cols-3">
                    <div>
                      <dt className="text-xs uppercase text-[color:var(--af-muted)]">Original</dt>
                      <dd>{replay.original_outcome ?? '—'}</dd>
                    </div>
                    <div>
                      <dt className="text-xs uppercase text-[color:var(--af-muted)]">Replayed</dt>
                      <dd>{replay.replayed_outcome ?? '—'}</dd>
                    </div>
                    <div>
                      <dt className="text-xs uppercase text-[color:var(--af-muted)]">Match</dt>
                      <dd>
                        {replay.matches_original === null
                          ? '—'
                          : replay.matches_original
                            ? 'yes'
                            : 'no'}
                      </dd>
                    </div>
                  </dl>
                  <p className="mt-3 text-sm">{replay.detail}</p>
                </article>
              )}
            </>
          )}
        </div>
      </div>
    </section>
  )
}
