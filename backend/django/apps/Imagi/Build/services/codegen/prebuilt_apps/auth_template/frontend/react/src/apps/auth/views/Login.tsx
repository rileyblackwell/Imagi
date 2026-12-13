import { Link } from 'react-router'
import { useSignInForm } from '@/apps/auth/hooks/useSignInForm'
import { TextField, PasswordField, SubmitButton } from '@/apps/auth/components'

export default function Login() {
  const { values, setField, serverError, busy, onSubmit } = useSignInForm()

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
          placeholder="Your username"
          disabled={busy}
        />

        <PasswordField
          value={values.password}
          onChange={setField('password')}
          name="password"
          label="Password"
          autoComplete="current-password"
          placeholder="Your password"
          disabled={busy}
        />

        {serverError ? <p className="auth-alert" role="alert">{serverError}</p> : null}

        <SubmitButton loading={busy} loadingText="Signing in…">Sign in</SubmitButton>
      </form>

      <p className="auth-switch">
        New here?{' '}
        <Link to="/auth/register">Create an account</Link>
      </p>
    </div>
  )
}
