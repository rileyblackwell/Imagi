import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import About from '../About.vue'

const stubs = {
  DefaultLayout: { template: '<div class="layout"><slot /></div>' },
  ClosingSection: { props: ['title', 'secondaryButtonTo'], template: '<div class="closing-stub">{{ title }} {{ secondaryButtonTo }}</div>' },
  ProductShot: { props: ['src'], template: '<img class="shot-stub" :src="src" />' },
  StatusBadge: { props: ['label'], template: '<span class="badge-stub">{{ label }}</span>' },
  LineIcon: true
}
const directives = { reveal: {} }

describe('About (Spotlight)', () => {
  const wrapper = () => mount(About, { global: { stubs, directives } })

  it('sits on the Spotlight stage and follows the site theme', () => {
    const root = wrapper().element as HTMLElement
    expect(root.classList.contains('spotlight')).toBe(true)
    expect(root.classList.contains('dark')).toBe(false)
  })

  it('labels deploying as coming soon, the tools as Beta, and shows one workspace shot', () => {
    const w = wrapper()
    expect(w.findAll('.badge-stub').map((b) => b.text())).toEqual(['Coming soon', 'Beta'])
    expect(w.findAll('.shot-stub').map((s) => s.attributes('src'))).toEqual(['/product/build-workspace.webp'])
  })

  it('says plainly that deploying and your own AI accounts are not live yet', () => {
    const text = wrapper().text().toLowerCase()
    expect(text).not.toMatch(/one-click deploy|deploy now/)
    expect(text).toContain('none of them is live yet')
    expect(text).toContain('connecting your own ai accounts aren’t available yet')
  })

  it('closes on the Spotlight prompt, pointing at the docs', () => {
    expect(wrapper().find('.closing-stub').text()).toBe('Try it on your idea /docs')
  })
})
