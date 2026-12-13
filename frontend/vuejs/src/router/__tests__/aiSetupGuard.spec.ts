import { describe, it, expect, vi, beforeEach } from 'vitest'
import { reactive } from 'vue'

const auth = vi.hoisted(() => ({ isAuthenticated: false, user: null as null | { id: number; username: string } }))
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => reactive(auth) }))
// Which AI accounts the server says are connected (null: it hasn't said).
const accounts = vi.hoisted(() => ({
  connected: null as null | string[],
  fetchConnected: async () => {},
}))
vi.mock('@/apps/imagi/build/stores/aiAccountsStore', () => ({ useAIAccountsStore: () => accounts }))

// jsdom has no scrolling; the router's scrollBehavior calls it.
window.scrollTo = (() => {}) as typeof window.scrollTo

import router from '@/router'

/**
 * The router's one guard, end to end: signed-in people heading into the
 * product meet "Connect your AI accounts" first, until they continue past it.
 */
describe('router: AI accounts setup comes before the projects page', () => {
  beforeEach(async () => {
    localStorage.clear()
    auth.isAuthenticated = false
    auth.user = null
    accounts.connected = null
    await router.push('/about')
  })

  it('registers the setup screen', () => {
    expect(router.resolve('/imagi/connect').name).toBe('ai-setup')
  })

  it('redirects to the setup screen the first time, from /imagi too', async () => {
    auth.isAuthenticated = true
    auth.user = { id: 3, username: 'ada' }
    await router.push('/imagi/projects')
    expect(router.currentRoute.value.name).toBe('ai-setup')

    await router.push('/about')
    await router.push('/imagi')
    expect(router.currentRoute.value.name).toBe('ai-setup')
  })

  it('goes straight to projects once setup is done', async () => {
    auth.isAuthenticated = true
    auth.user = { id: 3, username: 'ada' }
    localStorage.setItem('imagi:ai-setup-done:3', 'true')
    await router.push('/imagi/projects')
    expect(router.currentRoute.value.name).toBe('projects')
  })

  it('goes straight to projects for someone who already connected an AI account, on any browser', async () => {
    auth.isAuthenticated = true
    auth.user = { id: 3, username: 'ada' }
    accounts.connected = ['chatgpt']
    await router.push('/imagi/projects')
    expect(router.currentRoute.value.name).toBe('projects')
    expect(localStorage.getItem('imagi:ai-setup-done:3')).toBe('true')
  })

  it('keeps the setup screen reachable on purpose', async () => {
    auth.isAuthenticated = true
    auth.user = { id: 3, username: 'ada' }
    accounts.connected = ['chatgpt']
    await router.push('/imagi/connect')
    expect(router.currentRoute.value.name).toBe('ai-setup')
  })

  it('still sends visitors to sign in first', async () => {
    await router.push('/imagi/projects')
    expect(router.currentRoute.value.name).toBe('login')
    await router.push('/imagi/connect')
    expect(router.currentRoute.value.name).toBe('login')
  })
})
