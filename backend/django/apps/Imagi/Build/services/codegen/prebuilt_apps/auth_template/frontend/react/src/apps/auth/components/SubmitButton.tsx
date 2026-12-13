import type { ReactNode } from 'react'

interface SubmitButtonProps {
  loading?: boolean
  loadingText?: string
  children: ReactNode
}

export default function SubmitButton({ loading = false, loadingText = 'Working…', children }: SubmitButtonProps) {
  return (
    <button type="submit" className="auth-submit" disabled={loading} aria-busy={loading}>
      {loading ? <span className="auth-spinner" aria-hidden="true"></span> : null}
      <span>{loading ? loadingText : children}</span>
    </button>
  )
}
