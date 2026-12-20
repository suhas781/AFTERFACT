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

  it('maps outcome tones', () => {
    expect(outcomeTone('approved')).toBe('green')
    expect(outcomeTone('needs_review')).toBe('amber')
    expect(outcomeTone('blocked')).toBe('red')
  })
})
