# Changelog

## Week of 2026-12-13 (2026-12-06 to 2026-12-13)

### Added
- A dashboard page that shows hiring health at a glance: summary tiles for open jobs, active candidates, interviews this week and offer acceptance rate, a stage-funnel chart, and a jobs table, with filters to narrow results by job and date range. (#116)
- Hiring metrics behind the dashboard: a new read-only metrics overview covering open jobs, active candidates, per-stage counts, interviews this week, average days per stage, offer acceptance rate and average score per job. (#117)

### Fixed
- Metrics `job_id` filter now resolves an exact job title before falling back to the integer ID, so an all-digit title such as `"2026"` is no longer misinterpreted as a job ID (incident #124). (#126)