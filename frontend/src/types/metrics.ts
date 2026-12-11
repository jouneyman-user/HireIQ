export interface MetricsStage {
  stage: string
  count: number
}

export interface AvgDaysPerStage {
  stage: string
  avg_days: number | null
}

export interface AverageScorePerJob {
  job_id: number
  job_title: string
  candidates: number
  avg_score: number | null
}

export interface MetricsOverview {
  open_jobs_count: number
  active_candidates_count: number
  interviews_this_week: number
  /** 0–1 fraction, or null when there are no offers. */
  offer_acceptance_rate: number | null
  stages: MetricsStage[]
  avg_days_per_stage: AvgDaysPerStage[]
  average_score_per_job: AverageScorePerJob[]
}

export interface DashboardFilters {
  jobId: string // '' means "All jobs"
  from: string // 'YYYY-MM-DD' or ''
  to: string // 'YYYY-MM-DD' or ''
}