import { render, screen, waitFor, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, it, expect, beforeAll, afterAll, afterEach } from 'vitest'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import App from '../App'

const MOCK_RESUME = {
  id: 1,
  candidate_name: 'Alice',
  candidate_email: 'alice@test.com',
  original_filename: 'alice_cv.pdf',
  file_size_bytes: 1024,
  uploaded_at: '2026-05-14T12:00:00',
}

const MOCK_GENERATE_RESULT = {
  technical: [{ text: 'Q-T1', follow_up: 'FU-T1', what_to_listen_for: 'W-T1' }],
  behavioural: [{ text: 'Q-B1', follow_up: 'FU-B1', what_to_listen_for: 'W-B1' }],
  culture_fit: [{ text: 'Q-C1', follow_up: 'FU-C1', what_to_listen_for: 'W-C1' }],
}

const server = setupServer(
  http.get('/api/resumes/', () => {
    return HttpResponse.json([])
  }),
  http.post('/api/resumes/', () => {
    return HttpResponse.json(MOCK_RESUME, { status: 201 })
  }),
  http.post('/api/generate/', () => {
    return HttpResponse.json(MOCK_GENERATE_RESULT, { status: 200 })
  })
)

// Uploads a resume so that activeResumeId is set and the generate form is enabled.
async function activateResume() {
  await userEvent.type(screen.getByPlaceholderText('Candidate name'), 'Alice')
  await userEvent.type(screen.getByPlaceholderText('Candidate email'), 'alice@test.com')
  const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement
  fireEvent.change(fileInput, {
    target: { files: [new File(['%PDF-1.4'], 'alice_cv.pdf', { type: 'application/pdf' })] },
  })
  fireEvent.click(screen.getByRole('button', { name: /^upload resume$/i }))
  await waitFor(() => {
    expect(screen.getByRole('button', { name: /generate questions/i })).toBeEnabled()
  })
}

async function fillRoleAndGenerate() {
  await userEvent.type(screen.getByLabelText(/job title/i), 'Frontend Engineer')
  await userEvent.selectOptions(screen.getByLabelText(/seniority level/i), 'Senior')
  await userEvent.type(screen.getByLabelText(/key skills/i), 'TypeScript')
  await userEvent.keyboard('{Enter}')
  fireEvent.click(screen.getByRole('button', { name: /generate questions/i }))
}

beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

describe('App', () => {
  it('renders the HireIQ heading', () => {
    render(<App />)
    expect(screen.getByRole('heading', { level: 1, name: /hireiq/i })).toBeInTheDocument()
  })

  it('renders the upload form', () => {
    render(<App />)
    expect(screen.getByRole('heading', { level: 2, name: /upload resume/i })).toBeInTheDocument()
  })

  it('renders the uploaded resumes heading', () => {
    render(<App />)
    expect(screen.getByRole('heading', { level: 2, name: /uploaded resumes/i })).toBeInTheDocument()
  })

  it('shows empty state when no resumes are returned', async () => {
    render(<App />)
    await waitFor(() => {
      expect(screen.getByText(/no resumes uploaded yet/i)).toBeInTheDocument()
    })
  })

  it('displays uploaded resumes fetched on mount', async () => {
    server.use(
      http.get('/api/resumes/', () => {
        return HttpResponse.json([
          {
            id: 1,
            candidate_name: 'Alice',
            candidate_email: 'alice@test.com',
            original_filename: 'alice_cv.pdf',
            file_size_bytes: 1024,
            uploaded_at: '2026-05-14T12:00:00',
          },
        ])
      })
    )
    render(<App />)
    await waitFor(() => {
      expect(screen.getByText('Alice')).toBeInTheDocument()
    })
  })

  it('renders the job role form heading', () => {
    render(<App />)
    expect(screen.getByRole('heading', { level: 2, name: /job role/i })).toBeInTheDocument()
  })

  it('shows upload hint when no resume is active', () => {
    render(<App />)
    expect(
      screen.getByText(/upload a resume to enable question generation/i)
    ).toBeInTheDocument()
  })

  it('generate questions button is disabled when no resume is uploaded', () => {
    render(<App />)
    expect(screen.getByRole('button', { name: /generate questions/i })).toBeDisabled()
  })

  it('shows the loading skeleton while generation is pending, then the results', async () => {
    let release!: () => void
    const gate = new Promise<void>((resolve) => {
      release = resolve
    })
    server.use(
      http.post('/api/generate/', async () => {
        await gate
        return HttpResponse.json(MOCK_GENERATE_RESULT, { status: 200 })
      })
    )

    render(<App />)
    await activateResume()
    await fillRoleAndGenerate()

    expect(
      await screen.findByRole('status', { name: /generating questions/i })
    ).toBeInTheDocument()

    release()

    expect(
      await screen.findByRole('heading', { name: /generated questions/i })
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('status', { name: /generating questions/i })
    ).not.toBeInTheDocument()
  })

  it('shows a friendly inline error (not a blank screen) when generation returns 502', async () => {
    server.use(
      http.post('/api/generate/', () => {
        return HttpResponse.json({ detail: 'Claude API error: upstream' }, { status: 502 })
      })
    )

    render(<App />)
    await activateResume()
    await fillRoleAndGenerate()

    expect(
      await screen.findByText(/question generation is temporarily unavailable/i)
    ).toBeInTheDocument()
    expect(
      screen.queryByRole('heading', { name: /generated questions/i })
    ).not.toBeInTheDocument()
    expect(
      screen.queryByRole('status', { name: /generating questions/i })
    ).not.toBeInTheDocument()
  })
})
