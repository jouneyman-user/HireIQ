import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { QuestionSkeleton } from '../components/QuestionSkeleton'

describe('QuestionSkeleton', () => {
  it('renders a status region labelled "Generating questions…"', () => {
    render(<QuestionSkeleton />)
    expect(
      screen.getByRole('status', { name: /generating questions/i })
    ).toBeInTheDocument()
  })

  it('renders three category sections', () => {
    render(<QuestionSkeleton />)
    expect(screen.getAllByTestId('skeleton-section')).toHaveLength(3)
  })

  it('renders three card placeholders per category (9 total)', () => {
    render(<QuestionSkeleton />)
    expect(screen.getAllByTestId('skeleton-card')).toHaveLength(9)
  })
})
