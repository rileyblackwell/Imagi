import FieldIcon, { type FieldIconName } from './FieldIcon'

interface TextFieldProps {
  value?: string
  onChange: (value: string) => void
  name: string
  label: string
  icon?: FieldIconName
  type?: string
  autoComplete?: string
  placeholder?: string
  disabled?: boolean
  hasError?: boolean
  error?: string
}

export default function TextField({
  value = '',
  onChange,
  name,
  label,
  icon = 'user',
  type = 'text',
  autoComplete = 'off',
  placeholder = '',
  disabled = false,
  hasError = false,
  error = '',
}: TextFieldProps) {
  const id = `auth-${name}`
  return (
    <div className={`auth-field${hasError ? ' auth-field--error' : ''}`}>
      <label className="auth-label" htmlFor={id}>{label}</label>
      <div className="auth-control">
        <FieldIcon name={icon} />
        <input
          id={id}
          className="auth-input"
          value={value}
          name={name}
          type={type}
          autoComplete={autoComplete}
          placeholder={placeholder}
          disabled={disabled}
          aria-invalid={hasError || undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          onChange={(event) => onChange(event.target.value)}
        />
      </div>
      {error ? <p id={`${id}-error`} className="auth-field-error">{error}</p> : null}
    </div>
  )
}
