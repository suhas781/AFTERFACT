/** Typed contracts mirroring FastAPI response models used by the UI. */

/** Mirrors OpenAPI DecisionOutcome enum. */
export type DecisionOutcome =
  | 'PASS'
  | 'FAIL'
  | 'INSUFFICIENT_EVIDENCE'
  | 'REVIEW_REQUIRED'
  | string

export interface TimelineEvent {
  id: string
  event_type: string
  title: string
  subject_key: string | null
  recorded_at: string | null
  valid_from: string | null
  valid_to: string | null
  decision_at: string | null
  received_at: string | null
  sort_at: string
  related_decision_id: string | null
  related_entity_id: string | null
  summary: Record<string, unknown>
}

export interface TimelineResponse {
  events: TimelineEvent[]
  total: number
  filters: Record<string, unknown>
}

export interface DecisionEvidenceRead {
  assertion_id: string
  source_version_id: string
  evidence_role: string
  evidence_order: number
  predicate: string | null
  object_value: Record<string, unknown> | null
}

export interface DecisionSummary {
  id: string
  decision_key: string
  subject_key: string
  decision_type: string
  outcome: DecisionOutcome
  valid_at: string
  known_at: string
  policy_version_id: string
  decision_engine_version: string
  decided_at: string
  recorded_at: string
}

export interface DecisionDetail extends DecisionSummary {
  policy_content_hash: string
  snapshot_sha256: string
  snapshot_schema_version: string
  rule_results: Record<string, unknown>
  evidence: DecisionEvidenceRead[]
  application_version: string | null
  git_commit: string | null
}

export interface ReconstructionResponse {
  decision_id: string
  integrity_ok: boolean
  stored_snapshot_sha256: string
  recomputed_snapshot_sha256: string
  historical_decision: DecisionDetail
  snapshot_content: Record<string, unknown>
  note: string
}

export interface ReplayResponse {
  decision_id: string
  status: string
  original_outcome: string | null
  replayed_outcome: string | null
  matches_original: boolean | null
  detail: string
  original_decision_preserved: boolean
}

export type ImpactClassification =
  | 'unaffected'
  | 'informational'
  | 'review_suggested'
  | 'reassessment_required'
  | 'blocked_pending_verification'
  | string

export type ImpactCaseEventType =
  | 'opened'
  | 'review_started'
  | 'reassessment_requested'
  | 'dismissed'
  | 'resolved'

export interface ImpactCaseEventRead {
  id: string
  event_type: string
  actor_type: string
  actor_reference: string | null
  event_payload: Record<string, unknown>
  created_at: string
}

export interface ImpactCaseDetail {
  id: string
  decision_record_id: string
  trigger_type: string
  trigger_assertion_id: string | null
  trigger_policy_version_id: string | null
  classification: ImpactClassification
  reason_codes: string[]
  dependency_path: Record<string, unknown>[]
  original_decision_hash: string
  dedupe_fingerprint: string
  created_at: string
  status: string
  events: ImpactCaseEventRead[]
}
