import { render, screen, fireEvent } from '@testing-library/react'
import { describe, it, expect, vi } from 'vitest'
import { ResumeUpload } from '../components/ResumeUpload'

// ---------------------------------------------------------------------------
// Reproduction for issue #129:
// "Resume upload form rejects TXT files that the API now accepts"
//
// Since PR #118 (issue #40), POST /api/resumes/ accepts text/plain resumes
// (415 message: "Only PDF, DOCX and TXT files are accepted."), but the
// upload form still only allows PDF and DOCX.
// ---------------------------------------------------------------------------

describe('ResumeUpload — accepts TXT files like the API (issue #129)', () => {
  it('test_issue_129_accepts_text_plain_resume_without_error', () => {
    render(<ResumeUpload onUploaded={vi.fn()} />)

    const file = new File(['plain text resume'], 'resume.txt', {
      type: 'text/plain',
    })
    const input = document.querySelector(
      'input[type="file"]'
    ) as HTMLInputElement

    fireEvent.change(input, { target: { files: [file] } })

    // Expected: the TXT file is accepted (its name is shown in the drop zone)
    // and no error is displayed — matching the API which accepts text/plain.
    expect(screen.queryByText(/only pdf/i)).not.toBeInTheDocument()
    expect(screen.getByText('resume.txt')).toBeInTheDocument()
  })

  it('test_issue_129_file_picker_accept_attribute_includes_txt_and_text_plain', () => {
    render(<ResumeUpload onUploaded={vi.fn()} />)

    const input = document.querySelector(
      'input[type="file"]'
    ) as HTMLInputElement

    // Expected: the picker allows TXT files (accept contains .txt and text/plain)
    expect(input.accept).toContain('.txt')
    expect(input.accept).toContain('text/plain')
  })
})