/**
 * Development-only notes for frontend testing.
 *
 * These are NOT production data and must not be presented as live backend results.
 * Prefer real API responses. Use this module only to document labelled fixture intent.
 */
export const DEV_FIXTURE_LABEL = 'DEV FIXTURE — not production data'

export const SAMPLE_EMPTY_TIMELINE = {
  events: [],
  total: 0,
  filters: {},
  _label: DEV_FIXTURE_LABEL,
} as const
