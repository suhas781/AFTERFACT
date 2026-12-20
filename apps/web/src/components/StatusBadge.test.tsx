import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { StatusBadge, classificationTone, outcomeTone } from './StatusBadge'

describe('StatusBadge', () => {
  it('renders label', () => {
    render(<StatusBadge label="review_suggested" tone="amber" />)
    expect(screen.getByText('review_suggested')).toBeInTheDocument()
  })

  it('maps classification tones', () => {
    expect(classificationTone('reassessment_required')).toBe('red')
    expect(classificationTone('review_suggested')).toBe('amber')
    expect(classificationTone('informational')).toBe('teal')
  })

  it('maps OpenAPI outcome tones', () => {
    expect(outcomeTone('PASS')).toBe('green')
    expect(outcomeTone('REVIEW_REQUIRED')).toBe('amber')
    expect(outcomeTone('FAIL')).toBe('red')
  })
})
