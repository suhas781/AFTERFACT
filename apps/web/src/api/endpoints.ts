import { apiFetch } from './client'
import type {
  DecisionDetail,
  DecisionSummary,
  ImpactCaseDetail,
  ImpactCaseEventType,
  ReconstructionResponse,
  ReplayResponse,
  TimelineResponse,
} from './types'

export function fetchTimeline(params: {
  subject?: string
  recordedFrom?: string
  recordedTo?: string
  limit?: number
}): Promise<TimelineResponse> {
  const query = new URLSearchParams()
  if (params.subject) query.set('subject', params.subject)
  if (params.recordedFrom) query.set('recorded_from', params.recordedFrom)
  if (params.recordedTo) query.set('recorded_to', params.recordedTo)
  if (params.limit) query.set('limit', String(params.limit))
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiFetch<TimelineResponse>(`/api/v1/timeline${suffix}`)
}

export function listDecisions(): Promise<DecisionSummary[]> {
  return apiFetch<DecisionSummary[]>('/api/v1/decisions')
}

export function getDecision(id: string): Promise<DecisionDetail> {
  return apiFetch<DecisionDetail>(`/api/v1/decisions/${id}`)
}

export function reconstructDecision(id: string): Promise<ReconstructionResponse> {
  return apiFetch<ReconstructionResponse>(`/api/v1/decisions/${id}/reconstruction`)
}

export function replayDecision(id: string): Promise<ReplayResponse> {
  return apiFetch<ReplayResponse>(`/api/v1/decisions/${id}/replay`, {
    method: 'POST',
  })
}

export function listImpactCases(params: {
  classification?: string
  status?: string
  limit?: number
}): Promise<ImpactCaseDetail[]> {
  const query = new URLSearchParams()
  if (params.classification) query.set('classification', params.classification)
  if (params.status) query.set('status', params.status)
  if (params.limit) query.set('limit', String(params.limit))
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiFetch<ImpactCaseDetail[]>(`/api/v1/impact-cases${suffix}`)
}

export function getImpactCase(id: string): Promise<ImpactCaseDetail> {
  return apiFetch<ImpactCaseDetail>(`/api/v1/impact-cases/${id}`)
}

export function postImpactCaseEvent(
  caseId: string,
  eventType: ImpactCaseEventType,
  actorReference = 'web-ui',
): Promise<ImpactCaseDetail> {
  return apiFetch<ImpactCaseDetail>(`/api/v1/impact-cases/${caseId}/events`, {
    method: 'POST',
    body: JSON.stringify({
      event_type: eventType,
      actor_type: 'human',
      actor_reference: actorReference,
      event_payload: {},
    }),
  })
}
