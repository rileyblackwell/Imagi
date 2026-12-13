// Live checklist under the new-password field. The rules match
// registrationPasswordError in utils/validation.ts; the server applies
// Django's password validators on top.
export default function PasswordChecklist({ password = '' }: { password?: string }) {
  const rules = [
    { label: '8+ characters', met: password.length >= 8 },
    { label: 'One uppercase letter', met: /[A-Z]/.test(password) },
    { label: 'One lowercase letter', met: /[a-z]/.test(password) },
    { label: 'One number', met: /[0-9]/.test(password) },
  ]
  return (
    <ul className="auth-checklist" aria-label="Password requirements">
      {rules.map((rule) => (
        <li key={rule.label} className={`auth-check${rule.met ? ' auth-check--met' : ''}`}>
          <span className="auth-check-mark" aria-hidden="true"></span>
          {rule.label}
          <span className="sr-only">{rule.met ? '(done)' : '(not yet)'}</span>
        </li>
      ))}
    </ul>
  )
}
