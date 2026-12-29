import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ProductPanel, { PANEL_KINDS } from '../ProductPanel.vue'

describe('ProductPanel', () => {
  it('draws every kind, hidden from screen readers like a decorative picture', () => {
    for (const kind of PANEL_KINDS) {
      const root = mount(ProductPanel, { props: { kind } }).element as HTMLElement
      expect(root.getAttribute('aria-hidden')).toBe('true')
    }
  })

  it('leaves the edge of every drawn panel plain, since the frame around it is the lit one', () => {
    for (const kind of ['ai', 'deploy', 'repo', 'ask', 'services', 'costs']) {
      expect(mount(ProductPanel, { props: { kind } }).classes()).not.toContain('lit-box')
    }
  })

  it('uses the app’s own words for AI accounts', () => {
    const text = mount(ProductPanel, { props: { kind: 'ai' } }).text()
    expect(text).toContain('Your AI accounts')
    expect(text).toContain('Connected')
    expect(text).toContain('Coming soon')
  })

  it('shows no prices in the costs panel', () => {
    expect(mount(ProductPanel, { props: { kind: 'costs' } }).text()).not.toMatch(/\$\d/)
  })
})
