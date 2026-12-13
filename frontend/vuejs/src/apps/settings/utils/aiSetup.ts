/**
 * The first-time "Connect your AI accounts" screen.
 *
 * It is the first thing a signed-in person sees on the way into the product:
 * the projects page (and /imagi, which redirects there) sends them to it until
 * they have continued past it or skipped it once. That choice is remembered
 * per person in this browser, under `imagi:ai-setup-done:<id or username>`.
 *
 * Someone who has already connected an AI account never needs the screen, so
 * before showing it the guard asks the server; a connected account counts as
 * done (and is remembered), on any browser.
 */
import type { RouteLocationNormalized, RouteLocationRaw } from 'vue-router'

type Person = { id?: number | string | null; username?: string | null } | null | undefined

export const AI_SETUP_KEY_PREFIX = 'imagi:ai-setup-done:'

/** The routes that lead into the product and so wait behind the screen. */
const GATED_ROUTES = new Set(['projects', 'builder'])

export function aiSetupKey(user: Person): string {
  const who = user?.id ?? user?.username ?? 'me'
  return `${AI_SETUP_KEY_PREFIX}${who}`
}

export function isAiSetupDone(user: Person): boolean {
  try {
    return localStorage.getItem(aiSetupKey(user)) === 'true'
  } catch {
    // Storage blocked: never trap anyone on the screen.
    return true
  }
}

export function markAiSetupDone(user: Person): void {
  try {
    localStorage.setItem(aiSetupKey(user), 'true')
  } catch {
    // Storage blocked: the screen simply shows again next time.
  }
}

/**
 * Router guard step: where to go instead of `to`, or null to carry on.
 * Only signed-in people heading into the product are redirected.
 */
export function aiSetupRedirect(
  to: Pick<RouteLocationNormalized, 'name'>,
  auth: { isAuthenticated: boolean; user: Person },
): RouteLocationRaw | null {
  if (!auth.isAuthenticated) return null
  if (typeof to.name !== 'string' || !GATED_ROUTES.has(to.name)) return null
  if (isAiSetupDone(auth.user)) return null
  return { name: 'ai-setup' }
}

/**
 * The guard step the router runs: like aiSetupRedirect, but before sending
 * someone to the screen it asks whether they already have an AI account
 * connected. If they do, the screen is marked done and they carry on. If the
 * lookup fails, the screen shows as before.
 */
export async function resolveAiSetupRedirect(
  to: Pick<RouteLocationNormalized, 'name'>,
  auth: { isAuthenticated: boolean; user: Person },
  hasConnectedAccount: () => Promise<boolean>,
): Promise<RouteLocationRaw | null> {
  const redirect = aiSetupRedirect(to, auth)
  if (!redirect) return null
  try {
    if (await hasConnectedAccount()) {
      markAiSetupDone(auth.user)
      return null
    }
  } catch {
    // Unknown: show the screen; it can always be skipped.
  }
  return redirect
}
