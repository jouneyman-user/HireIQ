import { useEffect, useRef, useState } from 'react'
import { KpiTile } from '../components/KpiTile'
import { MetricsFilters } from '../components/MetricsFilters'
import { StageFunnel } from '../components/StageFunnel'
import { JobsTable } from '../components/JobsTable'
import { DashboardFilters, MetricsOverview } from '../types/metrics'

export default function DashboardPage() {
  const [filters, setFilters] = useState<DashboardFilters>({
    jobId: '',
    from: '',
    to: '',
  })
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading')
  const [metrics, setMetrics] = useState<MetricsOverview | null>(null)
  const reqIdRef = useRef(0)

  useEffect(() => {
    const reqId = ++reqIdRef.current

    const fetchMetrics = async () => {
      try {
        const params = new URLSearchParams()
        if (filters.jobId) params.set('job_id', filters.jobId)
        if (filters.from) params.set('from', filters.from)
        if (filters.to) params.set('to', filters.to)
        const qs = params.size > 0 ? `?${params.toString()}` : ''
        setStatus('loading')
        const res = await fetch(`/api/metrics/overview${qs}`)
        if (!res.ok) throw new Error(`HTTP ${res.status}`)
        const data: MetricsOverview = await res.json()
        if (reqId !== reqIdRef.current) return
        setMetrics(data)
        setStatus('ready')
      } catch {
        if (reqId !== reqIdRef.current) return
        setMetrics(null)
        setStatus('error')
      }
    }

    void fetchMetrics()
  }, [filters])

  const acceptance =
    metrics && metrics.offer_acceptance_rate !== null
      ? `${Math.round(metrics.offer_acceptance_rate * 100)}%`
      : '—'

  return (
    <main style={{ padding: 16 }}>
      <h1>Dashboard</h1>
      {status === 'loading' && <p>Loading…</p>}
      {status === 'error' && (
        <p style={{ color: 'red' }}>Failed to load dashboard metrics.</p>
      )}
      {status === 'ready' && metrics && (
        <>
          <MetricsFilters jobs={metrics.average_score_per_job.map((j) => j.job_title)} value={filters} onChange={setFilters} />
          <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap' }}>
            <KpiTile label="Open jobs" value={String(metrics.open_jobs_count)} />
            <KpiTile label="Active candidates" value={String(metrics.active_candidates_count)} />
            <KpiTile label="Interviews this week" value={String(metrics.interviews_this_week)} />
            <KpiTile label="Offer acceptance rate" value={acceptance} />
          </div>
          <StageFunnel stages={metrics.stages} />
          <JobsTable jobs={metrics.average_score_per_job} />
        </>
      )}
    </main>
  )
}