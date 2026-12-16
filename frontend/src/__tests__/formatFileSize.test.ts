import { describe, it, expect } from 'vitest'
import { formatFileSize } from '../utils/formatFileSize'

// ---------------------------------------------------------------------------
// Issue #164: "Resume list: show file size in MB for large files"
//
// The Size column in ResumeList always showed kilobytes, so a 4 MB resume
// appeared as "4096.0 KB". The new formatFileSize helper must show KB with
// one decimal below 1 MB and MB with one decimal at or above 1 MB.
// ---------------------------------------------------------------------------

describe('formatFileSize (issue #164)', () => {
  it('shows KB with one decimal for files under 1 MB', () => {
    expect(formatFileSize(512 * 1024)).toBe('512.0 KB')
  })

  it('shows MB with one decimal for files of 1 MB or more', () => {
    expect(formatFileSize(4 * 1024 * 1024)).toBe('4.0 MB')
    expect(formatFileSize(1024 * 1024)).toBe('1.0 MB')
  })
})