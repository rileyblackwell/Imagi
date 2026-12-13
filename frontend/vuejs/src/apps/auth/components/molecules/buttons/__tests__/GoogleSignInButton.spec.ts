import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ push }), useRoute: () => ({ query: {} }) }))

const auth = vi.hoisted(() => ({ setAuthState: vi.fn() }))
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => auth }))

const GoogleSignInAPI = vi.hoisted(() => ({ signIn: vi.fn() }))
vi.mock('@/apps/auth/services/googleSignIn', () => ({ GoogleSignInAPI }))

import GoogleSignInButton from '../GoogleSignInButton.vue'

const unavailable = (detail?: string) =>
  Object.assign(new Error('Request failed with status code 503'), {
    response: { status: 503, data: detail ? { detail } : {} },
  })

describe('GoogleSignInButton', () => {
  beforeEach(() => {
    push.mockReset()
    auth.setAuthState.mockReset()
    GoogleSignInAPI.signIn.mockReset()
  })

  it('is an outline pill that says Continue with Google, with no message yet', () => {
    const w = mount(GoogleSignInButton)
    const button = w.find('button')
    expect(button.text()).toBe('Continue with Google')
    expect(button.classes()).toContain('rounded-full')
    expect(button.classes()).not.toContain('sl-btn-lit')
    expect(w.find('svg').exists()).toBe(true)
    expect(w.find('[role="status"]').exists()).toBe(false)
  })

  it("shows the server's sentence under the button when sign-in isn't set up", async () => {
    GoogleSignInAPI.signIn.mockRejectedValue(unavailable("Google sign-in isn't set up yet."))
    const w = mount(GoogleSignInButton)
    await w.find('button').trigger('click')
    await flushPromises()
    expect(GoogleSignInAPI.signIn).toHaveBeenCalledTimes(1)
    const status = w.find('[role="status"]')
    expect(status.text()).toBe("Google sign-in isn't set up yet.")
    expect(push).not.toHaveBeenCalled()
    expect(w.find('button').attributes('disabled')).toBeUndefined()
  })

  it('falls back to a plain message when the server gives none', async () => {
    GoogleSignInAPI.signIn.mockRejectedValue(new Error('Network Error'))
    const w = mount(GoogleSignInButton)
    await w.find('button').trigger('click')
    await flushPromises()
    expect(w.find('[role="status"]').text()).toBe(
      "Google sign-in isn't set up yet. Use your username and password for now.",
    )
  })

  it('is off while the request is in flight, and asks only once', async () => {
    let fail!: (e: unknown) => void
    GoogleSignInAPI.signIn.mockReturnValue(new Promise((_, reject) => { fail = reject }))
    const w = mount(GoogleSignInButton)
    const button = w.find('button')
    await button.trigger('click')
    expect(button.attributes('disabled')).toBeDefined()
    expect(button.attributes('aria-busy')).toBe('true')
    await button.trigger('click')
    expect(GoogleSignInAPI.signIn).toHaveBeenCalledTimes(1)

    fail(unavailable())
    await flushPromises()
    expect(button.attributes('disabled')).toBeUndefined()
  })

  it('signs in and goes on once the server answers with a token', async () => {
    const user = { id: 1, username: 'ada' }
    GoogleSignInAPI.signIn.mockResolvedValue({ data: { token: 't0k', user } })
    const w = mount(GoogleSignInButton)
    await w.find('button').trigger('click')
    await flushPromises()
    expect(auth.setAuthState).toHaveBeenCalledWith(user, 't0k')
    expect(push).toHaveBeenCalledWith('/')
  })

  it('stays off while the form beside it is busy', () => {
    const w = mount(GoogleSignInButton, { props: { disabled: true } })
    expect(w.find('button').attributes('disabled')).toBeDefined()
  })
})
