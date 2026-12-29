import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import AuthLayout from '../AuthLayout.vue'

vi.mock('vue-router', () => ({
  useRoute: () => ({ meta: { title: 'Welcome Back', subtitle: 'Sign in to continue' } })
}))

const stubs = {
  DefaultLayout: { template: '<div class="layout"><slot /></div>' },
  ImagiLogo: true,
  RouterView: true
}

describe('AuthLayout (Frame)', () => {
  const wrapper = () => mount(AuthLayout, { global: { stubs } })

  it('sits on the Frame page theme and follows the site theme', () => {
    const root = wrapper().element as HTMLElement
    expect(root.classList.contains('frame')).toBe(true)
    expect(root.classList.contains('auth-frame')).toBe(true)
    expect(root.classList.contains('dark')).toBe(false)
  })

  it('keeps the form in one card, titled from the route', () => {
    const w = wrapper()
    expect(w.findAll('.auth-panel')).toHaveLength(1)
    expect(w.find('.auth-panel h1').text()).toBe('Welcome Back')
    expect(w.find('.auth-panel .auth-sub').text()).toBe('Sign in to continue')
  })

  it('lights the card itself and paints nothing behind it', () => {
    const w = wrapper()
    expect(w.find('.auth-panel').classes()).toContain('lit-box')
    expect(w.find('.fm-art').exists()).toBe(false)
  })

  it('draws no glow, dot grid or gradient edge', () => {
    const w = wrapper()
    expect(w.find('.sl-spot').exists()).toBe(false)
    expect(w.find('.sl-dots').exists()).toBe(false)
    expect(w.html()).not.toContain('sl-prompt-edge')
    expect(w.html()).not.toContain('sl-coral')
  })
})
