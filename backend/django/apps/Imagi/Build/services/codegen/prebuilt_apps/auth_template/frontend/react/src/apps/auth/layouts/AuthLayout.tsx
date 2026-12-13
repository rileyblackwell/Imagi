// The sign-in and register pages: one centered card. How it looks is decided
// entirely by styles/auth.css.
import { Link, Outlet, useMatches } from 'react-router'
import { brand } from '../brand'
import '../styles/auth.css'

interface AuthHandle {
  title?: string
  subtitle?: string
}

const headingId = 'auth-heading'

export default function AuthLayout() {
  // The page's heading comes from its route's handle (router/index.tsx).
  const matches = useMatches()
  const handle = (matches[matches.length - 1]?.handle ?? {}) as AuthHandle
  const title = String(handle.title || '')
  const subtitle = String(handle.subtitle || '')

  return (
    <div className="auth-theme auth-page">
      <div className="auth-backdrop" aria-hidden="true"></div>

      <header className="auth-header">
        <Link to="/" className="auth-brand">{brand.name}</Link>
      </header>

      <main className="auth-shell">
        <section className="auth-card" aria-labelledby={headingId}>
          <div className="auth-heading">
            <h1 id={headingId} className="auth-title">{title}</h1>
            {subtitle ? <p className="auth-subtitle">{subtitle}</p> : null}
          </div>

          <Outlet />
        </section>
      </main>
    </div>
  )
}
