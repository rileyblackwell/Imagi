"""
Scaffold for a new project's React frontend.

Every project Imagi creates is a React + Django app: a React frontend
(TypeScript, Vite, Tailwind, React Router, Zustand) in ``frontend/react`` and
a Django REST API in ``backend/django``. This module writes the frontend's
skeleton; the Django side and the shared pieces (vite.config, Tailwind,
PostCSS) come from ``templates``. Projects made before the switch keep their
Vue frontend, which ``templates`` still knows how to repair.

The layout mirrors the Vue one the build agents already know, so the same
conventions hold on both stacks:

* each feature is an app under ``src/apps/<app>/`` with its pages in
  ``views/`` and its routes in ``router/index.tsx``, which exports a
  ``routes`` array;
* ``src/router/index.tsx`` collects every app's routes into one router, so
  adding an app never means editing a central route table;
* ``src/shared/services/api.ts`` is the API client (token and CSRF headers)
  and ``src/shared/stores/auth.ts`` holds who is signed in.
"""
from __future__ import annotations

import json
import os

from . import templates as tpl

_PACKAGE_JSON_PATH = os.path.join(
    os.path.dirname(__file__), 'assets', 'frontend_package_react.json'
)


def frontend_package_json(project_name: str) -> dict:
    """The canonical React frontend package.json for ``project_name``.

    Like the Vue one, only the ``name`` differs between projects, so every
    React project shares one installed ``node_modules`` from the dependency
    store.
    """
    with open(_PACKAGE_JSON_PATH, 'r') as f:
        package_json = json.load(f)
    package_json['name'] = f"{tpl._sanitize_project_name(project_name).lower()}-frontend"
    return package_json


TSCONFIG = {
    "compilerOptions": {
        "target": "ES2022",
        "useDefineForClassFields": True,
        "lib": ["ES2022", "DOM", "DOM.Iterable"],
        "module": "ESNext",
        "skipLibCheck": True,
        "moduleResolution": "bundler",
        "resolveJsonModule": True,
        "isolatedModules": True,
        "noEmit": True,
        "jsx": "react-jsx",
        "strict": True,
        "noFallthroughCasesInSwitch": True,
        "baseUrl": ".",
        "paths": {
            "@/*": ["./src/*"]
        },
        "types": ["vite/client"]
    },
    "include": ["src"],
    "exclude": ["node_modules", "dist"]
}


def tailwind_config() -> str:
    return (
        "/** @type {import('tailwindcss').Config} */\n"
        "export default {\n"
        "  content: [\n"
        "    \"./index.html\",\n"
        "    \"./src/**/*.{js,ts,jsx,tsx}\",\n"
        "  ],\n"
        "  theme: {\n"
        "    extend: {},\n"
        "  },\n"
        "  plugins: [],\n"
        "}\n"
    )


def index_html(project_name: str) -> str:
    # The name lands in the page title as text, so keep it from closing the tag.
    safe_name = (project_name or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1.0">
    <link rel="icon" href="/favicon.ico">
    <title>{safe_name}</title>
  </head>
  <body>
    <noscript>This site needs JavaScript turned on.</noscript>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
"""


MAIN_TSX = """import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router'
import router from './router'
import { useAuthStore } from '@/shared/stores/auth'
import './assets/css/main.css'

// Check a stored sign-in with the server once, as the app starts.
void useAuthStore.getState().initAuth()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>
)
"""


ROUTER_TSX = """import { createBrowserRouter, type RouteObject } from 'react-router'
import NotFound from '@/shared/components/pages/NotFound'

// Every app under src/apps owns a router/index.tsx that exports a `routes`
// array. They are all collected here, so adding an app never means editing
// this file. The named `routes` export is the contract; a default export is
// accepted only when it is an array of routes. Anything else (most
// importantly a whole router made with createBrowserRouter) is ignored
// rather than allowed to take every page down with it.
type RouteModule = { routes?: unknown; default?: unknown }

const modules = import.meta.glob<RouteModule>('@/apps/**/router/index.{ts,tsx}', { eager: true })

const asRoutes = (value: unknown): RouteObject[] => (Array.isArray(value) ? (value as RouteObject[]) : [])
const pickRoutes = (mod: RouteModule): RouteObject[] => {
  const named = asRoutes(mod.routes)
  return named.length ? named : asRoutes(mod.default)
}

const appRoutes = Object.values(modules).flatMap(pickRoutes)

// The app may be served under a sub-path (Vite's base), which the router
// needs without its trailing slash.
const basename = import.meta.env.BASE_URL.replace(/\\/$/, '') || '/'

const router = createBrowserRouter(
  [
    // App routes discovered above (includes the home page at '/')
    ...appRoutes,
    // Anything else
    { path: '*', element: <NotFound /> },
  ],
  { basename }
)

export default router
"""


SHARED_CONFIG_TS = """// Centralized frontend configuration.
// API calls go to '/api' on the same host; in development Vite passes them
// on to this app's Django backend (see vite.config.ts).
const config = {
  apiUrl: '/api',
}

export default config
"""


SHARED_AUTH_STORE_TS = """import { create } from 'zustand'
import api from '@/shared/services/api'

// Who is signed in, for the whole app. The sign-in and register pages
// (src/apps/auth) fill it in; anything can read it:
//
//   const user = useAuthStore((s) => s.user)
//   const isAuthenticated = useAuthStore((s) => s.isAuthenticated)

export interface User {
  id: number
  email?: string
  username: string
  name?: string
  created_at?: string
  updated_at?: string
}

interface TokenData {
  value: string
  expires: number
}

const TOKEN_LIFETIME_MS = 24 * 60 * 60 * 1000 // 24 hours

function readJSON<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : fallback
  } catch {
    return fallback
  }
}

function storedToken(): string | null {
  const data = readJSON<TokenData | null>('token', null)
  if (!data?.value) return null
  if (data.expires && Date.now() > data.expires) {
    localStorage.removeItem('token')
    return null
  }
  return data.value
}

function storedUser(): User | null {
  return readJSON<User | null>('user', null)
}

function clearStored() {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
}

export interface AuthState {
  token: string | null
  user: User | null
  isAuthenticated: boolean
  initialized: boolean
  loading: boolean
  /** Record a successful sign-in (or clear it, given nulls). */
  setAuthState: (user: User | null, token: string | null) => void
  /** Check the stored sign-in with the server. Resolves to whether it holds. */
  initAuth: () => Promise<boolean>
  /** Forget the sign-in on this device. */
  clearAuth: () => Promise<void>
}

let pendingCheck: Promise<boolean> | null = null

export const useAuthStore = create<AuthState>((set, get) => {
  const token = storedToken()
  return {
    token,
    user: token ? storedUser() : null,
    isAuthenticated: !!token,
    initialized: false,
    loading: false,

    setAuthState: (user, token) => {
      if (user && token) {
        const data: TokenData = { value: token, expires: Date.now() + TOKEN_LIFETIME_MS }
        localStorage.setItem('token', JSON.stringify(data))
        localStorage.setItem('user', JSON.stringify(user))
        set({ user, token, isAuthenticated: true })
      } else {
        clearStored()
        set({ user: null, token: null, isAuthenticated: false })
      }
    },

    initAuth: () => {
      if (pendingCheck) return pendingCheck
      pendingCheck = (async () => {
        set({ loading: true })
        try {
          const token = storedToken()
          if (!token) {
            clearStored()
            set({ user: null, token: null, isAuthenticated: false })
            return false
          }
          try {
            const response = await api.get('/v1/auth/init/')
            if (response.data?.isAuthenticated) {
              localStorage.setItem('user', JSON.stringify(response.data.user))
              set({ user: response.data.user, token, isAuthenticated: true })
              return true
            }
            // The server no longer accepts this token.
            clearStored()
            set({ user: null, token: null, isAuthenticated: false })
            return false
          } catch (error) {
            // Couldn't reach the server: keep the stored sign-in for now.
            console.error('Could not check the sign-in with the server:', error)
            return get().isAuthenticated
          }
        } finally {
          set({ loading: false, initialized: true })
          pendingCheck = null
        }
      })()
      return pendingCheck
    },

    clearAuth: async () => {
      clearStored()
      set({ user: null, token: null, isAuthenticated: false })
    },
  }
})
"""


MAIN_CSS = tpl.vue_main_css()


NOT_FOUND_TSX = """import { Link } from 'react-router'

export default function NotFound() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50">
      <div className="text-center">
        <h1 className="text-6xl font-bold text-gray-900">404</h1>
        <p className="mt-4 text-gray-600">Page not found</p>
        <Link to="/" className="mt-6 inline-block text-indigo-600 hover:underline">
          Go home
        </Link>
      </div>
    </div>
  )
}
"""


def _write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(content)


def create_react_frontend_files(frontend_path: str, project_name: str, project_description: str | None) -> None:
    """Write a React frontend (Vite, TypeScript, Tailwind) into ``frontend_path``."""
    os.makedirs(frontend_path, exist_ok=True)
    _write(os.path.join(frontend_path, 'package.json'),
           json.dumps(frontend_package_json(project_name), indent=2))
    _write(os.path.join(frontend_path, 'vite.config.ts'), tpl.vite_config('react'))
    _write(os.path.join(frontend_path, 'tsconfig.json'), json.dumps(TSCONFIG, indent=2))
    _write(os.path.join(frontend_path, 'tailwind.config.js'), tailwind_config())
    _write(os.path.join(frontend_path, 'postcss.config.js'), tpl.postcss_config())
    _write(os.path.join(frontend_path, 'index.html'), index_html(project_name))
    create_react_src_files(frontend_path)


def create_react_src_files(frontend_path: str) -> None:
    """Write the React frontend's src/ skeleton. Apps are added afterwards."""
    src = os.path.join(frontend_path, 'src')
    for directory in ('apps', 'components', 'assets/css', 'shared/components/pages',
                      'shared/stores', 'shared/services'):
        os.makedirs(os.path.join(src, directory), exist_ok=True)
    _write(os.path.join(src, 'vite-env.d.ts'), '/// <reference types="vite/client" />\n')
    _write(os.path.join(src, 'main.tsx'), MAIN_TSX)
    _write(os.path.join(src, 'router', 'index.tsx'), ROUTER_TSX)
    _write(os.path.join(src, 'shared', 'config.ts'), SHARED_CONFIG_TS)
    _write(os.path.join(src, 'shared', 'stores', 'auth.ts'), SHARED_AUTH_STORE_TS)
    _write(os.path.join(src, 'shared', 'services', 'api.ts'), tpl.vue_api_service())
    _write(os.path.join(src, 'shared', 'components', 'pages', 'NotFound.tsx'), NOT_FOUND_TSX)
    _write(os.path.join(src, 'assets', 'css', 'main.css'), MAIN_CSS)


def readme(project_name: str, project_description: str | None) -> str:
    return (
        f"# {project_name}\n\n"
        f"{project_description or 'A web app with a React frontend and a Django backend.'}\n\n"
        "## Tech stack\n\n"
        "### Frontend (`frontend/react`)\n"
        "- **React 19** with TypeScript\n"
        "- **Vite** for development and building\n"
        "- **React Router** for pages\n"
        "- **Zustand** for shared state\n"
        "- **Tailwind CSS** for styling\n"
        "- **Axios** for talking to the backend\n\n"
        "### Backend (`backend/django`)\n"
        "- **Django** with **Django REST Framework**\n"
        "- **SQLite** in development\n\n"
        "## Getting started\n\n"
        "```bash\n"
        "cd frontend/react && npm install\n"
        "cd ../../backend/django && pipenv install && pipenv run python manage.py migrate\n"
        "cd ../.. && ./start-dev.sh\n"
        "```\n\n"
        "The frontend runs at http://localhost:5174 and passes `/api` calls on to the "
        "backend at http://localhost:8080.\n\n"
        "## Project structure\n\n"
        "```\n"
        f"{project_name}/\n"
        "├── frontend/react/\n"
        "│   └── src/\n"
        "│       ├── apps/<app>/          # One folder per feature\n"
        "│       │   ├── views/           # Pages, e.g. HomeView.tsx\n"
        "│       │   ├── router/index.tsx # Exports `routes`; picked up automatically\n"
        "│       │   ├── components/\n"
        "│       │   └── services/        # API calls for this feature\n"
        "│       ├── router/index.tsx     # Collects every app's routes\n"
        "│       ├── shared/services/api.ts  # API client (sign-in token, CSRF)\n"
        "│       ├── shared/stores/auth.ts   # Who is signed in\n"
        "│       └── main.tsx\n"
        "├── backend/django/\n"
        "│   ├── apps/<app>/              # One Django app per feature\n"
        "│   ├── api/                     # Mounts each app's API under /api/v1/\n"
        "│   └── manage.py\n"
        "└── README.md\n"
        "```\n\n"
        "## Building for production\n\n"
        "```bash\n"
        "cd frontend/react && npm run build\n"
        "```\n"
    )
