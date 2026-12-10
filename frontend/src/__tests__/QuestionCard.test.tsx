import { render, screen, fireEvent, waitFor, act } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { QuestionCard } from '../components/QuestionCard'

const QUESTION = {
  text: 'Describe a time you optimised a slow query.',
  follow_up: 'What was the measurable impact?',
  what_to_listen_for: 'Candidate should mention EXPLAIN ANALYSE and indexing strategies.',
}

const writeTextMock = vi.fn().mockResolvedValue(undefined)

beforeEach(() => {
  vi.clearAllMocks()
  Object.defineProperty(navigator, 'clipboard', {
    writable: true,
    configurable: true,
    value: { writeText: writeTextMock },
  })
})

afterEach(() => {
  vi.useRealTimers()
})

describe('QuestionCard', () => {
  it('renders the main question text with a 1-based index', () => {
    render(<QuestionCard question={QUESTION} index={2} />)
    expect(screen.getByText(/^3\.$/)).toBeInTheDocument()
    expect(screen.getByText(QUESTION.text)).toBeInTheDocument()
  })

  it('renders the follow-up text', () => {
    render(<QuestionCard question={QUESTION} index={0} />)
    expect(screen.getByText(/^Follow-up$/)).toBeInTheDocument()
    expect(screen.getByText(QUESTION.follow_up)).toBeInTheDocument()
  })

  it('renders the evaluation tip (what to listen for)', () => {
    render(<QuestionCard question={QUESTION} index={0} />)
    expect(screen.getByText(/^Evaluation tip$/)).toBeInTheDocument()
    expect(screen.getByText(QUESTION.what_to_listen_for)).toBeInTheDocument()
  })

  it('renders a copy button with aria-label "Copy question"', () => {
    render(<QuestionCard question={QUESTION} index={0} />)
    expect(screen.getByRole('button', { name: /copy question/i })).toBeInTheDocument()
  })

  it('calls clipboard.writeText with the formatted question, follow-up and tip', async () => {
    render(<QuestionCard question={QUESTION} index={0} />)
    fireEvent.click(screen.getByRole('button', { name: /copy question/i }))
    await waitFor(() => {
      expect(writeTextMock).toHaveBeenCalledTimes(1)
    })
    const written: string = writeTextMock.mock.calls[0][0]
    expect(written).toBe(
      [
        `Q1: ${QUESTION.text}`,
        `Follow-up: ${QUESTION.follow_up}`,
        `Tip: ${QUESTION.what_to_listen_for}`,
      ].join('\n')
    )
  })

  it('shows "Copied!" feedback after clicking copy', async () => {
    render(<QuestionCard question={QUESTION} index={0} />)
    fireEvent.click(screen.getByRole('button', { name: /copy question/i }))
    await waitFor(() => {
      expect(screen.getByText(/✓ Copied!/)).toBeInTheDocument()
    })
  })

  it('reverts to the default copy label after 2 seconds', async () => {
    vi.useFakeTimers()
    render(<QuestionCard question={QUESTION} index={0} />)
    fireEvent.click(screen.getByRole('button', { name: /copy question/i }))
    await act(async () => {})
    expect(screen.getByText(/✓ Copied!/)).toBeInTheDocument()
    act(() => {
      vi.advanceTimersByTime(2000)
    })
    expect(screen.getByText(/📋 Copy/)).toBeInTheDocument()
  })

  it('does not show "Copied!" when the clipboard write fails', async () => {
    writeTextMock.mockRejectedValueOnce(new Error('denied'))
    render(<QuestionCard question={QUESTION} index={0} />)
    fireEvent.click(screen.getByRole('button', { name: /copy question/i }))
    await act(async () => {})
    expect(screen.queryByText(/✓ Copied!/)).not.toBeInTheDocument()
  })
})
