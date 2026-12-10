import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { QuestionDisplay } from '../components/QuestionDisplay'

const writeTextMock = vi.fn().mockResolvedValue(undefined)

beforeEach(() => {
  vi.clearAllMocks()
  Object.defineProperty(navigator, 'clipboard', {
    writable: true,
    configurable: true,
    value: { writeText: writeTextMock },
  })
})

const QUESTIONS = {
  technical: [
    { text: 'T1', follow_up: 'T1-FU', what_to_listen_for: 'T1-Tip' },
    { text: 'T2', follow_up: 'T2-FU', what_to_listen_for: 'T2-Tip' },
    { text: 'T3', follow_up: 'T3-FU', what_to_listen_for: 'T3-Tip' },
  ],
  behavioural: [
    { text: 'B1', follow_up: 'B1-FU', what_to_listen_for: 'B1-Tip' },
    { text: 'B2', follow_up: 'B2-FU', what_to_listen_for: 'B2-Tip' },
    { text: 'B3', follow_up: 'B3-FU', what_to_listen_for: 'B3-Tip' },
  ],
  culture_fit: [
    { text: 'C1', follow_up: 'C1-FU', what_to_listen_for: 'C1-Tip' },
    { text: 'C2', follow_up: 'C2-FU', what_to_listen_for: 'C2-Tip' },
    { text: 'C3', follow_up: 'C3-FU', what_to_listen_for: 'C3-Tip' },
  ],
}

describe('QuestionDisplay', () => {
  it('renders the "Generated Questions" heading', () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    expect(screen.getByRole('heading', { name: /generated questions/i })).toBeInTheDocument()
  })

  it('renders all three category section headers', () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    expect(screen.getByRole('button', { name: /^technical/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^behavioural/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^culture fit/i })).toBeInTheDocument()
  })

  it('shows the question count in each section header', () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    expect(screen.getAllByText(/3 questions/)).toHaveLength(3)
  })

  it('renders all question cards by default (all sections expanded)', () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    for (const text of ['T1', 'T2', 'T3', 'B1', 'B2', 'B3', 'C1', 'C2', 'C3']) {
      expect(screen.getByText(text)).toBeInTheDocument()
    }
  })

  it('collapses a section when its header is clicked', () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    fireEvent.click(screen.getByRole('button', { name: /^technical/i }))
    expect(screen.queryByText('T1')).not.toBeInTheDocument()
    expect(screen.getByText('B1')).toBeInTheDocument()
  })

  it('re-expands a section when its header is clicked again', () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    const header = screen.getByRole('button', { name: /^technical/i })
    fireEvent.click(header) // collapse
    fireEvent.click(header) // expand
    expect(screen.getByText('T1')).toBeInTheDocument()
  })

  it('section header has aria-expanded="true" when open and "false" when collapsed', () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    const header = screen.getByRole('button', { name: /^technical/i })
    expect(header).toHaveAttribute('aria-expanded', 'true')
    fireEvent.click(header)
    expect(header).toHaveAttribute('aria-expanded', 'false')
  })

  it('renders a "Copy all questions" button', () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    expect(screen.getByRole('button', { name: /copy all questions/i })).toBeInTheDocument()
  })

  it('copy-all writes every category with its questions, follow-ups and tips', async () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    fireEvent.click(screen.getByRole('button', { name: /copy all questions/i }))
    await waitFor(() => {
      expect(writeTextMock).toHaveBeenCalledTimes(1)
    })
    const written: string = writeTextMock.mock.calls[0][0]
    expect(written).toContain('=== Technical ===')
    expect(written).toContain('=== Behavioural ===')
    expect(written).toContain('=== Culture Fit ===')
    expect(written).toContain('1. T1\n   Follow-up: T1-FU\n   Tip: T1-Tip')
    expect(written).toContain('3. B3\n   Follow-up: B3-FU\n   Tip: B3-Tip')
    expect(written).toContain('2. C2\n   Follow-up: C2-FU\n   Tip: C2-Tip')
  })

  it('shows "Copied!" feedback after copy-all', async () => {
    render(<QuestionDisplay questions={QUESTIONS} />)
    fireEvent.click(screen.getByRole('button', { name: /copy all questions/i }))
    await waitFor(() => {
      expect(screen.getByText(/✓ Copied!/)).toBeInTheDocument()
    })
  })

  it('renders an empty category gracefully with "0 questions"', () => {
    const sparse = { ...QUESTIONS, technical: [] }
    expect(() => render(<QuestionDisplay questions={sparse} />)).not.toThrow()
    expect(screen.getByText(/0 questions/)).toBeInTheDocument()
  })
})
