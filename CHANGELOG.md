# Changelog

## Unreleased

### Added
- Every API response now carries an `X-Request-ID` header for traceability: a valid client-supplied `X-Request-ID` (matching `^[A-Za-z0-9_-]{1,128}) is echoed back, otherwise a fresh UUID4 is generated. The middleware is applied outermost so the header is present on all responses, including errors, and CORS `expose_headers` makes it readable by the browser. Route handlers can read the same value from `request.state.request_id`. (#152)

## Week of 2026-12-13 (2026-12-06 to 2026-12-13)

### Added
- Resume text extraction: uploads of PDF and TXT resumes now have their plain text extracted and stored with the record, and every resumes API response reports `text_length` (never the full text). Scanned, empty or corrupt files still upload successfully (201) with an `extraction_warning` in the response; TXT (`text/plain`) is now an accepted upload type. `make migrate` adds the new column to existing databases safely. (#118)
- A dashboard page that shows hiring health at a glance: summary tiles for open jobs, active candidates, interviews this week and offer acceptance rate, a stage-funnel chart, and a jobs table, with filters to narrow results by job and date range. (#116)
- Hiring metrics behind the dashboard: a new read-only metrics overview covering open jobs, active candidates, per-stage counts, interviews this week, average days per stage, offer acceptance rate and average score per job. (#117)

### Fixed
- Metrics `job_id` filter now resolves an exact job title before falling back to the integer ID, so an all-digit title such as `"2026"` is no longer misinterpreted as a job ID (incident #124). (#126)
- A TXT resume containing only whitespace (spaces, blank lines, tabs) is now treated as having no text: the upload still succeeds (201) but reports `text_length: 0` with an `extraction_warning` (`"TXT file contains no text (only whitespace?)"`), matching the scanned-PDF behaviour. The PDF warning message is unchanged. (#134)

