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
import { savePendingIdea, takePendingIdea } from '@/apps/home/utils/pendingIdea'

/**
 * The router's one guard, end to end: signed-in people heading into the
 * product meet "Connect your AI accounts" first while nothing is connected.
 */
describe('router: AI accounts setup comes before the projects page', () => {
  beforeEach(async () => {
    localStorage.clear()
    sessionStorage.clear()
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

  it('lets people in for the rest of the visit after Skip for now', async () => {
    auth.isAuthenticated = true
    auth.user = { id: 3, username: 'ada' }
    sessionStorage.setItem('imagi:ai-setup-skipped:3', 'true')
    await router.push('/imagi/projects')
    expect(router.currentRoute.value.name).toBe('projects')
  })

  it('goes straight to projects for someone who already connected an AI account, on any browser', async () => {
    auth.isAuthenticated = true
    auth.user = { id: 3, username: 'ada' }
    accounts.connected = ['chatgpt']
    await router.push('/imagi/projects')
    expect(router.currentRoute.value.name).toBe('projects')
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

/**
 * Opening Imagi always lands on Connect your AI or Projects. The create page
 * opens only from the projects page's Create new app button, or from a home page
 * prompt with an idea typed in.
 */
describe('router: the create page opens only from the projects page', () => {
  beforeEach(async () => {
    localStorage.clear()
    sessionStorage.clear()
    auth.isAuthenticated = true
    auth.user = { id: 3, username: 'ada' }
    accounts.connected = ['chatgpt']
    await router.push('/about')
  })

  it('opens from the projects page', async () => {
    await router.push('/imagi/projects')
    await router.push('/imagi/projects/new')
    expect(router.currentRoute.value.name).toBe('project-create')
  })

  it('lands on projects when the create page is opened from anywhere else', async () => {
    await router.push('/imagi/projects/new')
    expect(router.currentRoute.value.name).toBe('projects')

    await router.push('/settings')
    await router.push('/imagi/projects/new')
    expect(router.currentRoute.value.name).toBe('projects')
  })

  it('opens from a home page prompt while the typed idea is waiting, and only then', async () => {
    savePendingIdea('A booking site for my barbershop')
    await router.push('/imagi/projects/new')
    expect(router.currentRoute.value.name).toBe('project-create')

    takePendingIdea()
    await router.push('/about')
    await router.push('/imagi/projects/new')
    expect(router.currentRoute.value.name).toBe('projects')
  })

  it('shows Connect your AI first when nothing is connected', async () => {
    accounts.connected = []
    await router.push('/imagi/projects/new')
    expect(router.currentRoute.value.name).toBe('ai-setup')
  })

  it('opens Imagi on projects from /imagi for someone with an AI connected', async () => {
    await router.push('/imagi')
    expect(router.currentRoute.value.name).toBe('projects')
  })
})
