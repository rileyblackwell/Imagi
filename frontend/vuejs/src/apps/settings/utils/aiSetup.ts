/**
 * The "Connect your AI accounts" step on the way into the product.
 *
 * Riley's rule: someone with no AI account connected sees Connect your AI as
 * the first screen when they open Imagi, before their projects. Once at least
 * one account is connected, the screen never shows again, and accounts are
 * managed in Settings > AI accounts only.
 *
 * So the guard asks the server (through the AI accounts store) each time
 * someone heads into the product. "Skip for now" lets them in for the rest of
 * this visit (sessionStorage, per person); the next visit asks again while
 * nothing is connected. If the server can't say, the screen shows; it can
 * always be skipped.
 */
import type { RouteLocationNormalized, RouteLocationRaw } from 'vue-router'

type Person = { id?: number | string | null; username?: string | null } | null | undefined

export const AI_SETUP_SKIP_PREFIX = 'imagi:ai-setup-skipped:'

/** The routes that lead into the product and so wait behind the screen. */
const GATED_ROUTES = new Set(['projects', 'builder', 'project-create'])

export function aiSetupSkipKey(user: Person): string {
  const who = user?.id ?? user?.username ?? 'me'
  return `${AI_SETUP_SKIP_PREFIX}${who}`
}

/** True when this person chose Skip for now earlier in this visit. */
export function isAiSetupSkipped(user: Person): boolean {
  try {
    return sessionStorage.getItem(aiSetupSkipKey(user)) === 'true'
  } catch {
    // Storage blocked: never trap anyone on the screen.
    return true
  }
}

/** Let this person into their projects for the rest of this visit. */
export function skipAiSetupForNow(user: Person): void {
  try {
    sessionStorage.setItem(aiSetupSkipKey(user), 'true')
  } catch {
    // Storage blocked: isAiSetupSkipped already lets them through.
  }
}

/**
 * Where to go instead of `to` before asking the server, or null to carry on.
 * Only signed-in people heading into the product who haven't skipped this
 * visit are candidates for the screen.
 */
export function aiSetupRedirect(
  to: Pick<RouteLocationNormalized, 'name'>,
  auth: { isAuthenticated: boolean; user: Person },
): RouteLocationRaw | null {
  if (!auth.isAuthenticated) return null
  if (typeof to.name !== 'string' || !GATED_ROUTES.has(to.name)) return null
  if (isAiSetupSkipped(auth.user)) return null
  return { name: 'ai-setup' }
}

/**
 * The guard step the router runs: like aiSetupRedirect, but first asks
 * whether the person already has an AI account connected. If they do, they
 * carry on to their projects. Nothing is remembered, so disconnecting the
 * last account brings the screen back.
 */
export async function resolveAiSetupRedirect(
  to: Pick<RouteLocationNormalized, 'name'>,
  auth: { isAuthenticated: boolean; user: Person },
  hasConnectedAccount: () => Promise<boolean>,
): Promise<RouteLocationRaw | null> {
  const redirect = aiSetupRedirect(to, auth)
  if (!redirect) return null
  try {
    if (await hasConnectedAccount()) return null
  } catch {
    // Unknown: show the screen; it can always be skipped.
  }
  return redirect
}
