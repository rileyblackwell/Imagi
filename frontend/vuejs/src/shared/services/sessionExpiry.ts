/**
 * Send someone whose sign-in has lapsed back to the sign-in page.
 *
 * The API client fires `imagi:auth-unauthorized` on every 401, but nothing
 * listened, so a token the server no longer accepts (signed out on another
 * device, say) left the app thinking it was signed in: every request in the
 * workspace failed and the page filled with errors. Now the first 401 is
 * checked against `/v1/auth/init/`, and if the server confirms the token is no
 * longer good, the stored sign-in is cleared and a signed-in page hands over to
 * the sign-in page, which brings them back to where they were afterwards.
 *
 * Confirming first keeps one odd 401 from signing anybody out.
 */
import type { Router } from 'vue-router'
import api from '@/shared/services/api'

export interface SessionAuth {
  isAuthenticated: boolean
  clearAuth: () => Promise<void> | void
}

export const UNAUTHORIZED_EVENT = 'imagi:auth-unauthorized'

// 401s from these are answers about the credentials just typed (or the init
// check itself), not a sign that the stored sign-in lapsed.
const IGNORED = /\/v1\/auth\/(signin|register|csrf|init|google|logout)\b/

async function signInStillGood(): Promise<boolean> {
  try {
    const { data } = await api.get('/v1/auth/init/')
    return !!data?.isAuthenticated
  } catch (error: any) {
    // Only a 401 means the token is gone; a network blip proves nothing.
    return error?.response?.status !== 401
  }
}

let installed: ((event: Event) => void) | null = null
let checking: Promise<void> | null = null

export function installSessionExpiryHandler(router: Router, getAuth: () => SessionAuth): void {
  if (typeof window === 'undefined') return
  if (installed) window.removeEventListener(UNAUTHORIZED_EVENT, installed)

  const handle = async () => {
    const auth = getAuth()
    if (!auth.isAuthenticated) return
    if (await signInStillGood()) return
    await auth.clearAuth()
    const current = router.currentRoute.value
    if (current.meta?.requiresAuth && current.name !== 'login') {
      await router.replace({ name: 'login', query: { redirect: current.fullPath } })
    }
  }

  installed = (event: Event) => {
    const url = (event as CustomEvent).detail?.url || ''
    if (IGNORED.test(url)) return
    // A workspace fires several requests at once; check once for all of them.
    if (checking) return
    checking = handle().finally(() => {
      checking = null
    })
  }
  window.addEventListener(UNAUTHORIZED_EVENT, installed)
}

/** For tests: wait for a check in progress. */
export function pendingSessionCheck(): Promise<void> | null {
  return checking
}
