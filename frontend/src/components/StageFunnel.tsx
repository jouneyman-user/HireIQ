import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { MetricsStage } from '../types/metrics'

export function StageFunnel({ stages }: { stages: MetricsStage[] }) {
  if (stages.length === 0) return <p>No stage data.</p>
  return (
    <div role="img" aria-label="Stage funnel" style={{ height: 300, marginTop: 24 }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={stages}>
          <XAxis dataKey="stage" />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Bar dataKey="count" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}