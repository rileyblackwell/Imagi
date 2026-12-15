import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => ({ isAuthenticated: false }) }))

import HeroSection, { EXAMPLES } from '../HeroSection.vue'

const stubs = { LineIcon: true }

function mockReducedMotion(reduce: boolean) {
  vi.stubGlobal('matchMedia', (q: string) => ({ matches: reduce && q.includes('reduce'), addEventListener() {}, removeEventListener() {} }))
}

describe('HeroSection', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('opens on the headline, with no badge above it', () => {
    mockReducedMotion(true)
    const wrapper = mount(HeroSection, { global: { stubs } })
    expect(wrapper.find('.sl-pill').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('Open source AI app builder')
    expect(wrapper.find('h1').exists()).toBe(true)
  })

  it('describes what Imagi does in plain words under the headline', () => {
    mockReducedMotion(true)
    const lede = mount(HeroSection, { global: { stubs } }).find('.hero-lede')
    expect(lede.text().replace(/\s+/g, ' ')).toBe(
      'Describe a website or web app and build it with Imagi. Connect your own AI accounts to power it, then deploy your app when it’s ready.',
    )
  })

  it('offers website, web app and mobile app as starting points', () => {
    mockReducedMotion(true)
    const text = mount(HeroSection, { global: { stubs } }).text()
    for (const label of ['Website', 'Web app', 'Mobile app']) expect(text).toContain(label)
    expect(text).not.toContain('Online store')
  })

  it('says under the prompt that building is free and paying starts at going live', () => {
    mockReducedMotion(true)
    expect(mount(HeroSection, { global: { stubs } }).text()).toContain(
      'Build free with your own AI subscription. Pay only when you’re ready to go live.',
    )
  })

  it('has no "See how it works" link', () => {
    mockReducedMotion(true)
    const wrapper = mount(HeroSection, { global: { stubs } })
    expect(wrapper.find('#hero-see-how-it-works').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('See how it works')
  })

  it('has nothing below the prompt but its own meta line', () => {
    mockReducedMotion(true)
    expect(mount(HeroSection, { global: { stubs } }).find('.outputs').exists()).toBe(false)
  })

  it('shows the build workspace in one painted frame below the prompt', () => {
    mockReducedMotion(true)
    const imgs = mount(HeroSection, { global: { stubs } }).findAll('.fm-art > img')
    expect(imgs.map((i) => i.attributes('src'))).toEqual(['/product/build-workspace.webp'])
    expect(imgs[0].attributes('loading')).toBe('eager')
  })

  it('keeps every word of the headline plain, with none highlighted', () => {
    mockReducedMotion(true)
    const h1 = mount(HeroSection, { global: { stubs } }).find('h1')
    expect(h1.text()).toBe('The open source way to build and deploy apps')
    expect(h1.find('em').exists()).toBe(false)
  })

  it('keeps a plain instruction in the box when motion is reduced', async () => {
    mockReducedMotion(true)
    const wrapper = mount(HeroSection, { global: { stubs } })
    vi.advanceTimersByTime(20000)
    await wrapper.vm.$nextTick()
    expect(wrapper.find('textarea').attributes('placeholder')).toBe('Describe what you want to build…')
  })

  it('types the example into the placeholder, and stops as soon as the visitor engages', async () => {
    mockReducedMotion(false)
    const wrapper = mount(HeroSection, { global: { stubs } })
    vi.advanceTimersByTime(1500)
    await wrapper.vm.$nextTick()
    const partial = wrapper.find('textarea').attributes('placeholder')!
    expect(EXAMPLES[0].startsWith(partial)).toBe(true)
    expect(partial.length).toBeLessThan(EXAMPLES[0].length)

    await wrapper.find('textarea').trigger('focus')
    vi.advanceTimersByTime(30000)
    await wrapper.vm.$nextTick()
    expect(wrapper.find('textarea').attributes('placeholder')).toBe('Describe what you want to build…')
  })
})
