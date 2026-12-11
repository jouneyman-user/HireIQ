import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { KpiTile } from '../components/KpiTile'
import { StageFunnel } from '../components/StageFunnel'
import { JobsTable } from '../components/JobsTable'
import { MetricsFilters } from '../components/MetricsFilters'
import { DashboardFilters } from '../types/metrics'

describe('KpiTile', () => {
  it('renders label and value', () => {
    render(<KpiTile label="Open jobs" value="4" />)
    expect(screen.getByText('Open jobs')).toBeInTheDocument()
    expect(screen.getByText('4')).toBeInTheDocument()
  })
})

describe('StageFunnel', () => {
  it('renders a chart region when stages are present', () => {
    render(<StageFunnel stages={[{ stage: 'applied', count: 5 }, { stage: 'screening', count: 3 }]} />)
    expect(screen.getByRole('img', { name: 'Stage funnel' })).toBeInTheDocument()
  })

  it('renders the empty placeholder when stages are empty', () => {
    render(<StageFunnel stages={[]} />)
    expect(screen.getByText('No stage data.')).toBeInTheDocument()
  })
})

describe('JobsTable', () => {
  it('renders a row per job', () => {
    render(
      <JobsTable
        jobs={[{ job_id: 1, job_title: 'Senior Engineer', candidates: 3, avg_score: 4.2 }]}
      />
    )
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /senior engineer/i })).toBeInTheDocument()
    expect(screen.getByRole('cell', { name: '4.2' })).toBeInTheDocument()
  })

  it('renders the empty placeholder when jobs are empty', () => {
    render(<JobsTable jobs={[]} />)
    expect(screen.getByText('No jobs.')).toBeInTheDocument()
  })
})

describe('MetricsFilters', () => {
  const value: DashboardFilters = { jobId: '', from: '', to: '' }

  it('renders an All-jobs option plus one option per job title', () => {
    render(<MetricsFilters jobs={['Senior Engineer', 'Product Manager']} value={value} onChange={() => {}} />)
    expect(screen.getByRole('option', { name: 'All jobs' })).toBeInTheDocument()
    expect(screen.getAllByRole('option')).toHaveLength(3)
  })

  it('reports the selected job through onChange', () => {
    const onChange = vi.fn()
    render(<MetricsFilters jobs={['Senior Engineer']} value={value} onChange={onChange} />)
    fireEvent.change(screen.getByLabelText('Job'), { target: { value: 'Senior Engineer' } })
    expect(onChange).toHaveBeenCalledWith({ jobId: 'Senior Engineer', from: '', to: '' })
  })

  it('reports date range changes through onChange', () => {
    const onChange = vi.fn()
    render(<MetricsFilters jobs={[]} value={value} onChange={onChange} />)
    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-12-01' } })
    expect(onChange).toHaveBeenCalledWith({ jobId: '', from: '2026-12-01', to: '' })
  })
})