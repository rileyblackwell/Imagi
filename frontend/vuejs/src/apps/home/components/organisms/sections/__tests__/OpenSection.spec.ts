import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import OpenSection from '../OpenSection.vue'

const stubs = { ProductPanel: true }
const directives = { reveal: {} }

describe('OpenSection (why build with Imagi)', () => {
  const wrapper = () => mount(OpenSection, { global: { stubs, directives } })

  it('opens with the title and one line on what Imagi is', () => {
    const w = wrapper()
    expect(w.find('h2').text()).toBe('Why build with Imagi')
    expect(w.find('.sl-lede').text().replace(/\s+/g, ' ')).toBe(
      'Imagi is an open-source app builder for everyone, whether you code or not. Describe anything from a simple site to a full web app, and Imagi helps you build it with the AI you already use.'
    )
  })

  it('gives three reasons, each a heading and one line, with no labels or sub-points', () => {
    const cards = wrapper().findAll('.fm-cols li')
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

  it('shows the reasons as pieces of the app, not icons', () => {
    const w = wrapper()
    expect(w.findAll('product-panel-stub').map((p) => p.attributes('kind'))).toEqual(['ai', 'deploy', 'repo'])
    expect(w.find('.sl-card__icon').exists()).toBe(false)
  })
})
