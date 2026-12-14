# Changelog

## Week of 2026-12-14 (2026-12-07 to 2026-12-14)

### Added
- The resume upload form now accepts TXT files, matching the API: the file picker and drop zone list PDF, DOCX and TXT, and the rejection message was updated accordingly. (#131)

### Fixed
- Interview question generation now trims each key skill and rejects requests whose skills are all blank or whitespace-only with a clear 422 error before any generation is attempted; skills with stray spaces (e.g. `" Python "`) are cleaned up first. (#137)
- Uploading an empty (0-byte) resume file is now rejected with a clear 422 error ("The file is empty.") instead of being accepted and stored as an empty record. (#123)

### Internal
- Documentation synced with this week's changes: the README and architecture docs now describe PDF/DOCX/TXT uploads (#132) and the 422 "file is empty" error on empty uploads (#127).
- Documentation synced with last week's changes (recorded for completeness since they merged inside this look-back window): metrics endpoint docs (#120), the title-before-id resolution fix (#130), whitespace-only TXT behaviour (#136), and blank key-skills validation (#138).
- The changelog itself was first recorded for the week of 2026-12-13 (#121).

## Week of 2026-12-13 (2026-12-06 to 2026-12-13)

### Added
- Resume text extraction: uploads of PDF and TXT resumes now have their plain text extracted and stored with the record, and every resumes API response reports `text_length` (never the full text). Scanned, empty or corrupt files still upload successfully (201) with an `extraction_warning` in the response; TXT (`text/plain`) is now an accepted upload type. `make migrate` adds the new column to existing databases safely. (#118)
- A dashboard page that shows hiring health at a glance: summary tiles for open jobs, active candidates, interviews this week and offer acceptance rate, a stage-funnel chart, and a jobs table, with filters to narrow results by job and date range. (#116)
- Hiring metrics behind the dashboard: a new read-only metrics overview covering open jobs, active candidates, per-stage counts, interviews this week, average days per stage, offer acceptance rate and average score per job. (#117)

### Fixed
- Metrics `job_id` filter now resolves an exact job title before falling back to the integer ID, so an all-digit title such as `"2026"` is no longer misinterpreted as a job ID (incident #124). (#126)
- A TXT resume containing only whitespace (spaces, blank lines, tabs) is now treated as having no text: the upload still succeeds (201) but reports `text_length: 0` with an `extraction_warning` (`"TXT file contains no text (only whitespace?)"`), matching the scanned-PDF behaviour. The PDF warning message is unchanged. (#134)

