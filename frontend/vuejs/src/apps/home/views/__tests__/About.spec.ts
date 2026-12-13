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

  it('opens with its own headline, one word lit', () => {
    const w = wrapper()
    expect(w.find('h1').text()).toBe('An idea is enough')
    expect(w.find('h1 .sl-run').text()).toBe('enough')
  })

  it('walks through why, start, build, what’s coming, the tools and the cost', () => {
    const w = wrapper()
    expect(w.findAll('h2').map((h) => h.text())).toEqual([
      'App builders should be open and affordable',
      'From a brief to a first version',
      'How the workspace works',
      'Where Imagi is headed',
      'Tools for running it',
      'What it costs today'
    ])
  })

  it('leads the why with open source and your own AI accounts', () => {
    const rowTitles = wrapper().findAll('.about-row__title').map((t) => t.text())
    expect(rowTitles.slice(0, 4)).toEqual(['Open source', 'Your AI, your plan', 'For everybody', 'Cheap to go live'])
  })

  it('names the first build, the workspace, the roadmap and the three tools', () => {
    const w = wrapper()
    const rowTitles = w.findAll('.about-row__title').map((t) => t.text())
    expect(rowTitles).toContain('The home page')
    expect(rowTitles).toContain('The coordinator')
    expect(rowTitles).toContain('Threads')
    expect(rowTitles).toContain('Connect your AI accounts')
    expect(rowTitles).toContain('Deploy in a few steps')
    expect(w.findAll('.sl-card__title').map((t) => t.text())).toEqual(['Sell', 'Market', 'Operate'])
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
