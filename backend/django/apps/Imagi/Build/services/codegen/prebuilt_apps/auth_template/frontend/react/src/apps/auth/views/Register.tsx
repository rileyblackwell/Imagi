import { Link } from 'react-router'
import { useRegisterForm } from '@/apps/auth/hooks/useRegisterForm'
import { TextField, PasswordField, PasswordChecklist, SubmitButton } from '@/apps/auth/components'

export default function Register() {
  // No terms checkbox: a new business has no terms page to link to yet.
  const { values, setField, errors, serverError, busy, onSubmit } = useRegisterForm({ requireTerms: false })

  return (
    <div className="auth-view">
      <form className="auth-form" noValidate onSubmit={onSubmit}>
        <TextField
          value={values.username}
          onChange={setField('username')}
          name="username"
          label="Username"
          icon="user"
          autoComplete="username"
          placeholder="At least 3 characters"
          disabled={busy}
          hasError={!!errors.username}
          error={errors.username}
        />

        <TextField
          value={values.email}
          onChange={setField('email')}
          name="email"
          type="email"
          label="Email"
          icon="mail"
          autoComplete="email"
          placeholder="you@example.com"
          disabled={busy}
          hasError={!!errors.email}
          error={errors.email}
        />

        <PasswordField
          value={values.password}
          onChange={setField('password')}
          name="password"
          label="Password"
          autoComplete="new-password"
          placeholder="Create a password"
          disabled={busy}
          hasError={!!errors.password}
          error={errors.password}
        />
        <PasswordChecklist password={values.password} />

        <PasswordField
          value={values.password_confirmation}
          onChange={setField('password_confirmation')}
          name="password_confirmation"
          label="Confirm password"
          autoComplete="new-password"
          placeholder="Type it again"
          disabled={busy}
          hasError={!!errors.password_confirmation}
          error={errors.password_confirmation}
        />

        {serverError ? <p className="auth-alert" role="alert">{serverError}</p> : null}

        <SubmitButton loading={busy} loadingText="Creating account…">Create account</SubmitButton>
      </form>

      <p className="auth-switch">
        Already have an account?{' '}
        <Link to="/auth/signin">Sign in</Link>
      </p>
    </div>
  )
}
