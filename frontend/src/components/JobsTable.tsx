import { AverageScorePerJob } from '../types/metrics'

const cellStyle = { padding: '6px 8px' }

export function JobsTable({ jobs }: { jobs: AverageScorePerJob[] }) {
  if (jobs.length === 0) return <p>No jobs.</p>
  return (
    <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: 24 }}>
      <thead>
        <tr>
          {['Job', 'Candidates', 'Avg score'].map((h) => (
            <th
              key={h}
              style={{ ...cellStyle, textAlign: 'left', borderBottom: '1px solid #ccc' }}
            >
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {jobs.map((j) => (
          <tr key={j.job_id}>
            <td style={cellStyle}>{j.job_title}</td>
            <td style={cellStyle}>{j.candidates}</td>
            <td style={cellStyle}>{j.avg_score === null ? '—' : j.avg_score}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}