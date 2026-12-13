import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import OpenSection from '../OpenSection.vue'

const stubs = {
  LineIcon: true,
  StatusBadge: { props: ['label'], template: '<span class="badge-stub">{{ label }}</span>' }
}
const directives = { reveal: {} }

describe('OpenSection (why Imagi)', () => {
  const wrapper = () => mount(OpenSection, { global: { stubs, directives } })

  it('names what sets Imagi apart', () => {
    expect(wrapper().find('h2').text()).toBe('Open, simple and yours')
  })

  it('shows open source, your own AI accounts and simple deploys', () => {
    const titles = wrapper().findAll('.sl-card__title > span:first-child').map((t) => t.text())
    expect(titles).toEqual(['Open source', 'Your own AI accounts', 'Simple, cheap deploys'])
  })

  it('marks only what is not built yet as coming soon', () => {
    const cards = wrapper().findAll('.sl-card')
    expect(cards[0].find('.badge-stub').exists()).toBe(false)
    expect(cards[1].find('.badge-stub').text()).toBe('Coming soon')
    expect(cards[2].find('.badge-stub').text()).toBe('Coming soon')
  })
})
