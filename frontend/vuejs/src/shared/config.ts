/*
 * Imagi Frontend Configuration
 *
 * WHERE THE API LIVES:
 * - Development: the Vite dev server proxies relative /api/* to this
 *   worktree's Django backend (see vite.config.ts). Nothing to set.
 * - Production: the SPA is static files on AWS Amplify Hosting, and the API is
 *   a different origin (the Django server, see deploy/aws/). Amplify's proxy
 *   rewrites can't carry the agent's long-lived SSE streams, so the browser
 *   calls the API origin directly. Set it at build time:
 *     VITE_API_ORIGIN=https://api.example.com
 *   (no trailing slash, no /api). Unset means same-origin relative /api.
 */

const apiOrigin = ((import.meta.env.VITE_API_ORIGIN as string | undefined) || '')
  .trim()
  .replace(/\/+$/, '')

const config = {
  /** Origin of the API, or '' when the API is same-origin. */
  apiOrigin,
  /** Base URL of every API request: `<apiOrigin>/api`. */
  apiUrl: `${apiOrigin}/api`,
}

/** Absolute (or same-origin relative) URL for an `/api/...` path. */
export function apiPath(path: string): string {
  return `${apiOrigin}${path.startsWith('/') ? path : `/${path}`}`
}

export default config
