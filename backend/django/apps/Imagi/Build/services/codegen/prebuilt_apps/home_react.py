"""
The home app's React files: the shared site layout, the three public pages
and their router. home.py documents why the app is shaped this way and holds
what both stacks share (the theme and the page list); this module is only the
React half.
"""
from __future__ import annotations

# Every page of the site renders inside this layout (the home router nests
# its routes under it), so the header, navigation and footer are written once
# and are the same on every page. The sign-in links live here too. Pages
# write only their own content. The header shows the first few pages and
# folds the rest into a More menu, so a long page list never crowds it.
SITE_LAYOUT_TSX = """import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import { useAuthStore } from '../../auth/stores/index'
import { brand } from '../../auth/brand'
import { sitePages } from '../site-pages'
import '../styles/theme.css'
import '../styles/site-layout.css'

// Pages shown in the header before the rest fold into More.
const HEADER_LINKS = 6

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `site-link text-sm font-medium whitespace-nowrap${isActive ? ' active' : ''}`

export default function SiteLayout() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const user = useAuthStore((s) => s.user)
  const logout = useAuthStore((s) => s.logout)
  const navigate = useNavigate()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const [moreOpen, setMoreOpen] = useState(false)
  const year = new Date().getFullYear()

  const links = sitePages.filter((p) => p.path !== '/')
  const primary = links.length > HEADER_LINKS + 1 ? links.slice(0, HEADER_LINKS) : links
  const more = links.slice(primary.length)

  // Close the menus whenever the page changes.
  useEffect(() => {
    setMenuOpen(false)
    setMoreOpen(false)
  }, [location.pathname, location.search, location.hash])

  const signOut = () => {
    logout(navigate).catch((error) => console.error(error))
  }

  return (
    <div className="site min-h-screen flex flex-col">
      <header className="site-header">
        <nav className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-4" aria-label="Main">
          <div className="flex items-center justify-between gap-6">
            <Link to="/" className="site-brand min-w-0 truncate lg:shrink-0 text-xl font-bold tracking-tight">{brand.name}</Link>
            <div className="hidden lg:flex min-w-0 flex-1 items-center justify-end gap-x-6">
              {primary.map((p) => (
                <NavLink key={p.path} to={p.path} end className={linkClass}>{p.label}</NavLink>
              ))}
              {more.length > 0 && (
                <div className="relative">
                  <button type="button" className="site-link text-sm font-medium" aria-expanded={moreOpen} onClick={() => setMoreOpen(!moreOpen)}>More</button>
                  {moreOpen && (
                    <div className="site-menu absolute right-0 z-30 mt-3 flex w-56 flex-col gap-1 p-2">
                      {more.map((p) => (
                        <Link key={p.path} to={p.path} className="site-menu-link px-3 py-2 text-sm font-medium">{p.label}</Link>
                      ))}
                    </div>
                  )}
                </div>
              )}
              {isAuthenticated ? (
                <>
                  <span className="site-muted text-sm">{user?.username}</span>
                  <button type="button" className="site-link text-sm font-medium" onClick={signOut}>Sign out</button>
                </>
              ) : (
                <>
                  <Link to="/auth/signin" className="site-link text-sm font-medium whitespace-nowrap">Sign in</Link>
                  <Link to="/auth/register" className="site-button px-4 py-2 text-sm font-semibold whitespace-nowrap">Create account</Link>
                </>
              )}
            </div>
            <button
              type="button"
              className="lg:hidden -mr-2 p-2 site-link"
              aria-expanded={menuOpen}
              aria-label="Menu"
              onClick={() => setMenuOpen(!menuOpen)}
            >
              <svg className="h-6 w-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
                {menuOpen ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
              </svg>
            </button>
          </div>
          {menuOpen && (
            <div className="site-menu lg:hidden mt-4 flex flex-col gap-1 p-2">
              {links.map((p) => (
                <Link key={p.path} to={p.path} className="site-menu-link px-3 py-2 font-medium">{p.label}</Link>
              ))}
              {isAuthenticated ? (
                <button type="button" className="site-menu-link px-3 py-2 text-left font-medium" onClick={signOut}>Sign out</button>
              ) : (
                <>
                  <Link to="/auth/signin" className="site-menu-link px-3 py-2 font-medium">Sign in</Link>
                  <Link to="/auth/register" className="site-button px-3 py-2 text-center font-semibold">Create account</Link>
                </>
              )}
            </div>
          )}
        </nav>
      </header>

      <main className="flex-grow">
        <Outlet />
      </main>

      <footer className="site-footer">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10 flex flex-col gap-6 sm:flex-row sm:items-start sm:justify-between">
          <div className="site-brand text-lg font-bold">{brand.name}</div>
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            {sitePages.map((p) => (
              <Link key={p.path} to={p.path} className="site-muted text-sm hover:underline">{p.label}</Link>
            ))}
          </div>
          <div className="site-muted text-sm">&copy; {year} {brand.name}</div>
        </div>
      </footer>
    </div>
  )
}
"""

# The layout's own styles (a Vue component keeps these in a scoped style
# block; React keeps them beside the layout). Colours, corners and fonts all
# come from theme.css, so this file never needs to change per business.
SITE_LAYOUT_CSS = """/* The shared header, navigation and footer. Colours, corners and fonts
   come from theme.css. */
.site {
  background: var(--site-bg);
  color: var(--site-text);
  font-family: var(--site-font-body);
}
.site-header {
  position: sticky;
  top: 0;
  z-index: 20;
  background: color-mix(in srgb, var(--site-bg) 88%, transparent);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--site-border);
}
.site-brand {
  font-family: var(--site-font-heading);
  color: var(--site-text);
}
.site-link {
  color: var(--site-muted);
  transition: color 0.15s;
}
.site-link:hover,
.site-link.active {
  color: var(--site-text);
}
.site-muted {
  color: var(--site-muted);
}
.site-button {
  background: var(--site-accent);
  color: var(--site-on-accent);
  border-radius: var(--site-radius);
  transition: opacity 0.15s;
}
.site-button:hover {
  opacity: 0.9;
}
.site-menu {
  background: var(--site-surface);
  border: 1px solid var(--site-border);
  border-radius: var(--site-radius);
  box-shadow: 0 12px 32px rgb(15 23 42 / 0.12);
}
.site-menu-link {
  color: var(--site-text);
  border-radius: calc(var(--site-radius) - 4px);
}
.site-menu-link:hover {
  background: var(--site-bg);
}
.site-footer {
  border-top: 1px solid var(--site-border);
}
.site a:focus-visible,
.site button:focus-visible {
  outline: 2px solid var(--site-accent);
  outline-offset: 2px;
}
"""

# The home page's starting content. The header, navigation and footer come
# from the shared layout, so a page is just its own content.
HOME_VIEW_TSX = """import { Link } from 'react-router'

export default function HomeView() {
  return (
    <section className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-24 text-center">
      <h1 className="text-4xl sm:text-5xl font-bold mb-6" style={{ fontFamily: 'var(--site-font-heading)' }}>Welcome</h1>
      <p className="text-xl max-w-3xl mx-auto mb-10" style={{ color: 'var(--site-muted)' }}>
        Welcome to your new project. Sign in or create an account to get started.
      </p>
      <div className="flex flex-wrap items-center justify-center gap-4">
        <Link
          to="/auth/register"
          className="px-8 py-4 font-semibold"
          style={{ background: 'var(--site-accent)', color: 'var(--site-on-accent)', borderRadius: 'var(--site-radius)' }}
        >
          Get started
        </Link>
        <Link
          to="/auth/signin"
          className="px-8 py-4 font-semibold"
          style={{ border: '1px solid var(--site-border)', borderRadius: 'var(--site-radius)' }}
        >
          Sign in
        </Link>
      </div>
    </section>
  )
}
"""


def _jsx_text(text: str) -> str:
    """Plain text made safe to sit between JSX tags."""
    return (
        text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        .replace('{', '&#123;').replace('}', '&#125;')
    )


def placeholder_view_tsx(component: str, heading: str, blurb: str) -> str:
    """A self-contained placeholder page's content.

    Imports nothing: this is what the project serves if the first build never
    runs (no AI account connected) or if this page's subagent is discarded, so
    it has to stand on its own. The shared layout supplies the header.
    """
    return f"""export default function {component}() {{
  return (
    <section className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-24 text-center">
      <h1 className="text-5xl font-bold mb-6" style={{{{ fontFamily: 'var(--site-font-heading)' }}}}>{_jsx_text(heading)}</h1>
      <p className="text-xl max-w-3xl mx-auto" style={{{{ color: 'var(--site-muted)' }}}}>{_jsx_text(blurb)}</p>
    </section>
  )
}}
"""


ABOUT_VIEW_TSX = placeholder_view_tsx('AboutView', 'About', 'The story behind this business.')

CONTACT_VIEW_TSX = placeholder_view_tsx('ContactView', 'Contact', 'Get in touch with this business.')


# The one router for all three public pages. Written out in full: it is the
# file that must be correct and complete before any subagent starts.
HOME_ROUTER_TSX = """import type { RouteObject } from 'react-router'
import SiteLayout from '../layouts/SiteLayout'
import HomeView from '../views/HomeView'
import AboutView from '../views/AboutView'
import ContactView from '../views/ContactView'

// Every page renders inside SiteLayout, which holds the shared header,
// navigation and footer.
const routes: RouteObject[] = [
  {
    path: '/',
    element: <SiteLayout />,
    children: [
      {
        path: '/',
        id: 'home-view',
        element: <HomeView />,
        handle: { requiresAuth: false, title: 'Home' }
      },
      {
        path: '/about',
        id: 'about-view',
        element: <AboutView />,
        handle: { requiresAuth: false, title: 'About' }
      },
      {
        path: '/contact',
        id: 'contact-view',
        element: <ContactView />,
        handle: { requiresAuth: false, title: 'Contact' }
      }
    ]
  }
]

export { routes }
"""

HOME_VIEWS_INDEX_TS = """export { default as HomeView } from './HomeView'
export { default as AboutView } from './AboutView'
export { default as ContactView } from './ContactView'
"""
