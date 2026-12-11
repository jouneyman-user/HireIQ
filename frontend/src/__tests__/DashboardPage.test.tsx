import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { describe, it, expect, beforeAll, afterAll, afterEach } from 'vitest'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import DashboardPage from '../pages/DashboardPage'
import { MetricsOverview } from '../types/metrics'

const fixture: MetricsOverview = {
  open_jobs_count: 4,
  active_candidates_count: 12,
  interviews_this_week: 3,
  offer_acceptance_rate: 0.667,
  stages: [
    { stage: 'applied', count: 5 },
    { stage: 'screening', count: 3 },
  ],
  avg_days_per_stage: [{ stage: 'applied', avg_days: 2.4 }],
  average_score_per_job: [
    { job_id: 1, job_title: 'Senior Engineer', candidates: 3, avg_score: 4.2 },
  ],
}

const server = setupServer(
  http.get('/api/metrics/overview', () => {
    return HttpResponse.json(fixture)
  })
)

beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

describe('DashboardPage', () => {
  it('shows loading state initially', async () => {
    server.use(
      http.get('/api/metrics/overview', async () => {
        await new Promise((r) => setTimeout(r, 50))
        return HttpResponse.json(fixture)
      })
    )
    render(<DashboardPage />)
    expect(screen.getByText('Loading…')).toBeInTheDocument()
  })

  it('renders KPI tiles, funnel and jobs table from the API', async () => {
    render(<DashboardPage />)
    await waitFor(() =>
      expect(
        screen.getByRole('heading', { level: 1, name: /dashboard/i })
      ).toBeInTheDocument()
    )
    expect(screen.getByText('Open jobs')).toBeInTheDocument()
    expect(screen.getByText('4', { selector: 'div' })).toBeInTheDocument()
    expect(screen.getByText('Active candidates')).toBeInTheDocument()
    expect(screen.getByText('12')).toBeInTheDocument()
    expect(screen.getByText('Interviews this week')).toBeInTheDocument()
    expect(screen.getByText('Interviews this week').parentElement).toHaveTextContent('3')
    expect(screen.getByText('Offer acceptance rate')).toBeInTheDocument()
    expect(screen.getByText('Offer acceptance rate').parentElement).toHaveTextContent('67%')
    expect(screen.getByRole('img', { name: 'Stage funnel' })).toBeInTheDocument()
    const table = screen.getByRole('table')
    expect(within(table).getByRole('row', { name: /senior engineer/i })).toBeInTheDocument()
  })

  it('refetches when a filter changes and omits empty params', async () => {
    const captured: URLSearchParams[] = []
    server.use(
      http.get('/api/metrics/overview', ({ request }) => {
        captured.push(new URL(request.url).searchParams)
        return HttpResponse.json(fixture)
      })
    )
    render(<DashboardPage />)
    await waitFor(() => expect(captured.length).toBe(1))
    fireEvent.change(screen.getByLabelText('Job'), {
      target: { value: 'Senior Engineer' },
    })
    await waitFor(() => expect(captured.length).toBe(2))
    expect(captured[1].get('job_id')).toBe('Senior Engineer')
    expect(captured[1].has('from')).toBe(false)
    expect(captured[1].has('to')).toBe(false)
    expect(captured[0].size).toBe(0)
  })

  it('guards against stale responses', async () => {
    let requestCount = 0
    server.use(
      http.get('/api/metrics/overview', async () => {
        requestCount += 1
        if (requestCount === 1) {
          await new Promise((r) => setTimeout(r, 50))
          return HttpResponse.json({ ...fixture, open_jobs_count: 99 })
        }
        return HttpResponse.json(fixture)
      })
    )
    server.use(
      http.get('/api/metrics/overview', async () => {
        await new Promise((r) => setTimeout(r, 10))
        return HttpResponse.json(fixture)
      })
    )
    render(<DashboardPage />)
    await waitFor(() => expect(screen.getByLabelText('Job')).toBeInTheDocument())
    fireEvent.change(screen.getByLabelText('Job'), {
      target: { value: 'Senior Engineer' },
    })
    await waitFor(() => expect(screen.getByText('4', { selector: 'div' })).toBeInTheDocument())
    expect(screen.queryByText('99')).toBeNull()
  })

  it('empty state shows zeros and placeholders', async () => {
    server.use(
      http.get('/api/metrics/overview', () => {
        return HttpResponse.json({
          open_jobs_count: 0,
          active_candidates_count: 0,
          interviews_this_week: 0,
          offer_acceptance_rate: null,
          stages: [],
          avg_days_per_stage: [],
          average_score_per_job: [],
        })
      })
    )
    render(<DashboardPage />)
    await waitFor(() => expect(screen.getByText('Open jobs')).toBeInTheDocument())
    expect(screen.getByText('Open jobs').parentElement).toHaveTextContent('0')
    expect(screen.getByText('Offer acceptance rate').parentElement).toHaveTextContent('—')
    expect(screen.getByText('No stage data.')).toBeInTheDocument()
    expect(screen.getByText('No jobs.')).toBeInTheDocument()
    expect(screen.queryByText(/failed to load/i)).toBeNull()
  })

  it('shows error message on 500', async () => {
    server.use(
      http.get('/api/metrics/overview', () => {
        return HttpResponse.json({ detail: 'boom' }, { status: 500 })
      })
    )
    render(<DashboardPage />)
    await waitFor(() =>
      expect(screen.getByText('Failed to load dashboard metrics.')).toBeInTheDocument()
    )
    expect(screen.queryByRole('img', { name: 'Stage funnel' })).toBeNull()
  })

  it('shows error message on network failure', async () => {
    server.use(
      http.get('/api/metrics/overview', () => {
        return HttpResponse.error()
      })
    )
    render(<DashboardPage />)
    await waitFor(() =>
      expect(screen.getByText('Failed to load dashboard metrics.')).toBeInTheDocument()
    )
  })
})