import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import OpenSection from '../OpenSection.vue'

const stubs = { ProductPanel: true }
const directives = { reveal: {} }

describe('OpenSection (why build with Imagi)', () => {
  const wrapper = () => mount(OpenSection, { global: { stubs, directives } })

  it('opens with the title and one line on what Imagi is', () => {
    const w = wrapper()
    const h2 = w.find('h2')
    // Screen readers hear the plain title; the painted dot wordmark is hidden from them
    expect(h2.find('.sr-only').text()).toBe('Imagi')
    expect(h2.text().replace('imag\u0131', '').replace(/\s+/g, ' ').trim()).toBe('Why build with Imagi')
    expect(w.find('.sl-lede').text().replace(/\s+/g, ' ')).toBe(
      'Imagi is an open-source app builder for everyone, whether you code or not. Describe anything from a simple site to a full web app, and Imagi helps you build it with the AI you already use.'
    )
  })

  it('sets the brand in the title as the nav bar\'s painted dot wordmark, at the heading\'s size', () => {
    const mark = wrapper().find('h2 .wordmark')
    expect(mark.exists()).toBe(true)
    expect(mark.attributes('aria-hidden')).toBe('true')
    expect(mark.classes()).toContain('text-[1em]')
    expect(mark.find('.wordmark__dot').exists()).toBe(true)
  })

  it('gives three reasons, each a heading and one line, with no labels or sub-points', () => {
    const cards = wrapper().findAll('.fm-tiles > li')
    expect(cards.map((c) => c.find('h3').text())).toEqual([
      'Bring your own AI',
      'Launch when you\u2019re ready',
      'Open and transparent'
    ])
    expect(cards.map((c) => c.find('p').text())).toEqual([
      'Connect the AI subscription you already pay for, so there\u2019s no extra AI bill.',
      'One click puts your app online with its own link.',
      'Imagi is open source, so nothing\u2019s hidden, you\u2019re never locked in, and you\u2019re free to change Imagi itself to make it your own.'
    ])
    expect(wrapper().find('.sl-highlights').exists()).toBe(false)
  })

  it('keeps each reason in one painted tile, with a picture on all but the open source one', () => {
    const tiles = wrapper().findAll('.fm-tiles > li')
    expect(tiles.map((t) => t.findAll('product-panel-stub').map((p) => p.attributes('kind')))).toEqual([['ai'], ['deploy'], []])
    expect(tiles.every((t) => t.classes().includes('fm-art'))).toBe(true)
  })

  it('shows the reasons as pieces of the app, not icons', () => {
    const w = wrapper()
    expect(w.findAll('product-panel-stub').map((p) => p.attributes('kind'))).toEqual(['ai', 'deploy'])
    expect(w.find('.sl-card__icon').exists()).toBe(false)
  })
})
