import { useState } from 'react'
import FieldIcon from './FieldIcon'

interface PasswordFieldProps {
  value?: string
  onChange: (value: string) => void
  name: string
  label: string
  autoComplete?: string
  placeholder?: string
  disabled?: boolean
  hasError?: boolean
  error?: string
}

export default function PasswordField({
  value = '',
  onChange,
  name,
  label,
  autoComplete = 'current-password',
  placeholder = '',
  disabled = false,
  hasError = false,
  error = '',
}: PasswordFieldProps) {
  const [visible, setVisible] = useState(false)
  const id = `auth-${name}`
  return (
    <div className={`auth-field${hasError ? ' auth-field--error' : ''}`}>
      <label className="auth-label" htmlFor={id}>{label}</label>
      <div className="auth-control">
        <FieldIcon name="lock" />
        <input
          id={id}
          className="auth-input auth-input--password"
          value={value}
          name={name}
          type={visible ? 'text' : 'password'}
          autoComplete={autoComplete}
          placeholder={placeholder}
          disabled={disabled}
          aria-invalid={hasError || undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          onChange={(event) => onChange(event.target.value)}
        />
        <button
          type="button"
          className="auth-reveal"
          aria-label={visible ? 'Hide password' : 'Show password'}
          aria-pressed={visible}
          onClick={() => setVisible((v) => !v)}
        >
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12Z" />
            <circle cx="12" cy="12" r="3" />
            {visible ? <path d="m3 3 18 18" /> : null}
          </svg>
        </button>
      </div>
      {error ? <p id={`${id}-error`} className="auth-field-error">{error}</p> : null}
    </div>
  )
}
