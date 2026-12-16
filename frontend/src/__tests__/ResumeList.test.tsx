import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { ResumeList } from '../components/ResumeList'

// ---------------------------------------------------------------------------
// Issue #166: "Resume list: make candidate email a clickable mailto link"
//
// The Email column used to show the candidate's email as plain text, forcing
// recruiters to copy it by hand. It must be a mailto: link instead.
// ---------------------------------------------------------------------------

describe('ResumeList — candidate email is a mailto link (issue #166)', () => {
  it('test_issue_166_renders_email_as_mailto_link', () => {
    render(
      <ResumeList
        resumes={[
          {
            id: 1,
            candidate_name: 'Jane Doe',
            candidate_email: 'jane@example.com',
            original_filename: 'jane-doe.pdf',
            file_size_bytes: 2048,
            uploaded_at: '2026-12-16T07:00:00Z',
          },
        ]}
      />
    )

    const link = screen.getByRole('link', { name: 'jane@example.com' })
    expect(link).toHaveAttribute('href', 'mailto:jane@example.com')
  })
})