import { ChangeEvent } from 'react'
import { DashboardFilters } from '../types/metrics'

const controlStyle = { marginLeft: 4, padding: 4 }

export function MetricsFilters({
  jobs,
  value,
  onChange,
}: {
  jobs: string[]
  value: DashboardFilters
  onChange: (next: DashboardFilters) => void
}) {
  const handleJobChange = (e: ChangeEvent<HTMLSelectElement>) => {
    onChange({ ...value, jobId: e.target.value })
  }

  const handleFromChange = (e: ChangeEvent<HTMLInputElement>) => {
    onChange({ ...value, from: e.target.value })
  }

  const handleToChange = (e: ChangeEvent<HTMLInputElement>) => {
    onChange({ ...value, to: e.target.value })
  }

  return (
    <div style={{ marginBottom: 16 }}>
      <label htmlFor="metrics-filter-job">Job</label>
      <select
        id="metrics-filter-job"
        aria-label="Job"
        value={value.jobId}
        onChange={handleJobChange}
        style={controlStyle}
      >
        <option value="">All jobs</option>
        {jobs.map((title) => (
          <option key={title} value={title}>
            {title}
          </option>
        ))}
      </select>
      <label htmlFor="metrics-filter-from" style={{ marginLeft: 12 }}>
        From
      </label>
      <input
        id="metrics-filter-from"
        type="date"
        aria-label="From"
        value={value.from}
        onChange={handleFromChange}
        style={controlStyle}
      />
      <label htmlFor="metrics-filter-to" style={{ marginLeft: 12 }}>
        To
      </label>
      <input
        id="metrics-filter-to"
        type="date"
        aria-label="To"
        value={value.to}
        onChange={handleToChange}
        style={controlStyle}
      />
    </div>
  )
}