import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('@/apps/home/services/healthService', () => ({
  checkBackendHealth: vi.fn().mockResolvedValue({ status: 'ok', database: 'ok' })
}))

import Home from '../Home.vue'

const stubs = {
  DefaultLayout: { template: '<div class="layout"><slot /></div>' },
  HeroSection: true,
  OpenSection: true,
  FeaturesSection: true,
  DeploySection: true,
  ClosingSection: true
}

describe('Home (Spotlight)', () => {
  it('renders the page, navbar and footer included, on the Spotlight stage, following the site theme', () => {
    // The light and dark palettes both live in spotlight.css, keyed off the
    // `.dark` class the theme store puts on <html>, so the page never forces dark.
    const root = mount(Home, { global: { stubs } }).element as HTMLElement
    expect(root.classList.contains('spotlight')).toBe(true)
    expect(root.classList.contains('frame-home')).toBe(true)
    expect(root.classList.contains('dark')).toBe(false)
    expect(root.querySelector('.layout')).not.toBeNull()
  })

  it('no longer shows the business tools section', () => {
    const html = mount(Home, { global: { stubs } }).html()
    expect(html).not.toContain('key-features-section')
  })

  it('has one "Why build with Imagi" section in place of "What Imagi is" and "Why Imagi"', () => {
    const html = mount(Home, { global: { stubs } }).html()
    expect(html).not.toContain('intro-section')
    expect(html.split('<open-section-stub').length - 1).toBe(1)
  })

  it('keeps the sections in order and closes on the Spotlight closing section', () => {
    const html = mount(Home, { global: { stubs } }).html()
    const order = ['hero-section', 'open-section', 'features-section', 'deploy-section', 'closing-section']
      .map((tag) => html.indexOf(`<${tag}-stub`))
    expect(order.every((i) => i >= 0)).toBe(true)
    expect([...order].sort((a, b) => a - b)).toEqual(order)
  })
})
