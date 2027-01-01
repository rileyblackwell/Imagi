import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import About from '../About.vue'

const stubs = {
  DefaultLayout: { template: '<div class="layout"><slot /></div>' },
  ClosingSection: { props: ['title', 'secondaryButtonTo'], template: '<div class="closing-stub">{{ title }} {{ secondaryButtonTo }}</div>' },
  ArtFrame: { props: ['src'], template: '<div class="shot-stub" :data-src="src"><slot /></div>' },
}
const directives = { reveal: {} }

describe('About (Frame)', () => {
  const wrapper = () => mount(About, { global: { stubs, directives } })

  it('is a Frame page and follows the site theme', () => {
    const root = wrapper().element as HTMLElement
    expect(root.classList.contains('frame')).toBe(true)
    expect(root.classList.contains('dark')).toBe(false)
  })

  it('keeps every word of the headline plain, with none highlighted', () => {
    const h1 = wrapper().find('h1')
    expect(h1.text()).toBe('An idea is enough')
    expect(h1.find('em').exists()).toBe(false)
    expect(wrapper().find('.sl-grad-text').exists()).toBe(false)
  })

  it('follows the homepage: 01 Build, then 02 Deploy, with its pictures', () => {
    const w = wrapper()
    const headings = w.findAll('h2, h3').map((h) => h.text())
    for (const heading of ['Build your app', 'Start with a short brief', 'Keep building by asking', 'Put it online, simply']) {
      expect(headings).toContain(heading)
    }
    expect(headings.indexOf('Build your app')).toBeLessThan(headings.indexOf('Put it online, simply'))
    expect(w.findAll('.shot-stub').map((s) => s.attributes('data-src') || 'map')).toEqual([
      '/product/create-an-app.webp',
      '/product/workspace-chat.webp',
      'map'
    ])
    expect(w.findAll('.shot-stub')[2].find('.fm-map').exists()).toBe(true)
  })

  it('covers deploying and your own AI, and no longer calls deploying or your own AI coming soon', () => {
    const text = wrapper().text()
    expect(text).toContain('When your app is ready, one click puts it online with its own link.')
    expect(text).toContain('You build with the AI subscription you already pay for')
    expect(text).toContain('Coming later. You’ll be able to bring in an app')
    expect(text.toLowerCase()).not.toMatch(/coming soon|not live yet|aren’t available yet/)
  })

  it('keeps each section to three points, ending on what it costs', () => {
    const w = wrapper()
    const lists = w.findAll('.fm-points')
    expect(lists.map((list) => list.findAll('li').length)).toEqual([3, 3, 3, 3, 3])
    expect(lists[0].findAll('h3').map((h) => h.text())).toEqual(['For everyone', 'Low cost to deploy', 'Open source'])
    expect(lists[4].findAll('h3').map((h) => h.text())).toEqual(['Free to build', 'AI on your own plan', 'Online from $10 a month'])
  })

  it('closes on the idea prompt, pointing at the docs', () => {
    expect(wrapper().find('.closing-stub').text()).toBe('Try it on your idea /docs')
  })
})
