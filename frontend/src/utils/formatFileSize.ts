// Issue #164: format resume file sizes readably.
// Files under 1 MB show KB with one decimal (e.g. "512.0 KB");
// files of 1 MB or more show MB with one decimal (e.g. "4.0 MB").
export function formatFileSize(bytes: number): string {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }
  return `${(bytes / 1024).toFixed(1)} KB`
}