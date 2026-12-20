import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import * as endpoints from '../api/endpoints'
import { EvidenceTimelinePage } from './EvidenceTimelinePage'

describe('EvidenceTimelinePage', () => {
  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('renders empty state', async () => {
    vi.spyOn(endpoints, 'fetchTimeline').mockResolvedValue({
      events: [],
      total: 0,
      filters: {},
    })
    render(
      <MemoryRouter>
        <EvidenceTimelinePage />
      </MemoryRouter>,
    )
    await waitFor(() => {
      expect(screen.getByText('No timeline events')).toBeInTheDocument()
    })
  })

  it('renders temporal labels for an event', async () => {
    vi.spyOn(endpoints, 'fetchTimeline').mockResolvedValue({
      events: [
        {
          id: 'decision_creation:1',
          event_type: 'decision_creation',
          title: 'Decision demo',
          subject_key: 'supplier:SUP-001',
          recorded_at: '2026-12-20T10:00:00Z',
          valid_from: '2026-12-21T00:00:00Z',
          valid_to: null,
          decision_at: '2026-12-20T10:00:00Z',
          received_at: null,
          sort_at: '2026-12-20T10:00:00Z',
          related_decision_id: '11111111-1111-1111-1111-111111111111',
          related_entity_id: '11111111-1111-1111-1111-111111111111',
          summary: {},
        },
      ],
      total: 1,
      filters: {},
    })
    render(
      <MemoryRouter>
        <EvidenceTimelinePage />
      </MemoryRouter>,
    )
    await waitFor(() => {
      expect(screen.getByText('Decision demo')).toBeInTheDocument()
      expect(screen.getByText('Recorded time (UTC)')).toBeInTheDocument()
      expect(screen.getByText('Valid time (UTC)')).toBeInTheDocument()
      expect(screen.getByText('Decision time (UTC)')).toBeInTheDocument()
      expect(screen.getByText('Source received time (UTC)')).toBeInTheDocument()
    })
  })
})
