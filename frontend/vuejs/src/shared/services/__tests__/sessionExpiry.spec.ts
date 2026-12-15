import { describe, it, expect, beforeEach, vi } from 'vitest'
import { createRouter, createMemoryHistory } from 'vue-router'

const apiMock = vi.hoisted(() => ({ get: vi.fn() }))
vi.mock('@/shared/services/api', () => ({ default: apiMock }))

import {
  installSessionExpiryHandler,
  pendingSessionCheck,
  UNAUTHORIZED_EVENT,
} from '@/shared/services/sessionExpiry'

const Blank = { template: '<div />' }

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/', name: 'home', component: Blank },
      { path: '/auth/signin', name: 'login', component: Blank },
      { path: '/products/build/:id', name: 'workspace', component: Blank, meta: { requiresAuth: true } },
    ],
  })
}

function fire(url: string) {
  window.dispatchEvent(new CustomEvent(UNAUTHORIZED_EVENT, { detail: { url } }))
}

async function settle() {
  await Promise.resolve()
  const pending = pendingSessionCheck()
  if (pending) await pending
}

describe('a sign-in the server no longer accepts', () => {
  let router: ReturnType<typeof makeRouter>
  let auth: { isAuthenticated: boolean; clearAuth: ReturnType<typeof vi.fn> }

  beforeEach(async () => {
    apiMock.get.mockReset()
    auth = {
      isAuthenticated: true,
      clearAuth: vi.fn(async () => {
        auth.isAuthenticated = false
      }),
    }
    router = makeRouter()
    await router.push('/products/build/50')
    installSessionExpiryHandler(router, () => auth)
  })

  it('signs out and goes to the sign-in page, coming back afterwards', async () => {
    apiMock.get.mockRejectedValue({ response: { status: 401 } })
    fire('/v1/builder/50/pages/')
    await settle()
    await router.isReady()

    expect(apiMock.get).toHaveBeenCalledWith('/v1/auth/init/')
    expect(auth.clearAuth).toHaveBeenCalledTimes(1)
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/products/build/50')
  })

  it('checks once when many requests fail together', async () => {
    apiMock.get.mockRejectedValue({ response: { status: 401 } })
    fire('/v1/builder/50/pages/')
    fire('/v1/builder/50/directories/')
    fire('/v1/payments/usage/')
    await settle()

    expect(apiMock.get).toHaveBeenCalledTimes(1)
    expect(auth.clearAuth).toHaveBeenCalledTimes(1)
  })

  it('stays signed in when the server says the sign-in is still good', async () => {
    apiMock.get.mockResolvedValue({ data: { isAuthenticated: true } })
    fire('/v1/builder/50/pages/')
    await settle()

    expect(auth.clearAuth).not.toHaveBeenCalled()
    expect(router.currentRoute.value.name).toBe('workspace')
  })

  it('stays signed in when the check itself cannot reach the server', async () => {
    apiMock.get.mockRejectedValue(new Error('Network error'))
    fire('/v1/builder/50/pages/')
    await settle()

    expect(auth.clearAuth).not.toHaveBeenCalled()
  })

  it('ignores a wrong password on the sign-in form', async () => {
    fire('/v1/auth/signin/')
    await settle()

    expect(apiMock.get).not.toHaveBeenCalled()
    expect(auth.clearAuth).not.toHaveBeenCalled()
  })

  it('does nothing for someone already signed out', async () => {
    auth.isAuthenticated = false
    fire('/v1/builder/50/pages/')
    await settle()

    expect(apiMock.get).not.toHaveBeenCalled()
  })
})
