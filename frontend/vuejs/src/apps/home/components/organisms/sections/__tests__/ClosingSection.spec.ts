import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }) }))
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => ({ isAuthenticated: false }) }))

import ClosingSection from '../ClosingSection.vue'

const stubs = { RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' } }
const directives = { reveal: {} }

describe('ClosingSection', () => {
  const wrapper = () => mount(ClosingSection, { global: { stubs, directives } })

  it('keeps pricing one quiet link away, with the free-plan footnote', () => {
    const w = wrapper()
    expect(w.find('a').attributes('href')).toBe('/payments/pricing')
    expect(w.text()).toContain('Free to build. No card needed.')
  })

  it('on the home page, mirrors the hero: plain title, starting choices, the same free line', () => {
    const w = mount(ClosingSection, {
      global: { stubs, directives },
      props: {
        eyebrow: '',
        title: 'Build your app the open way',
        promptSize: 'lg',
        suggestions: [{ label: 'Website', text: 'A simple website for my ' }],
        footnote: 'Build free with your own AI subscription.'
      }
    })
    expect(w.find('h2').text()).toBe('Build your app the open way')
    expect(w.find('h2 em').exists()).toBe(false)
    expect(w.find('.sl-eyebrow').exists()).toBe(false)
    expect(w.text()).toContain('Website')
    expect(w.text()).toContain('Build free with your own AI subscription.')
  })

  it('still lights a word when a page asks for one', () => {
    const w = mount(ClosingSection, {
      global: { stubs, directives },
      props: { title: 'Build your app the open way', titleAccent: 'open' }
    })
    expect(w.find('h2 em.sl-run').text()).toBe('open')
  })

  it('keeps its plain look elsewhere: eyebrow, unlit title, no starting choices', () => {
    const w = wrapper()
    expect(w.find('.sl-eyebrow').text()).toBe('Get started')
    expect(w.find('h2 em').exists()).toBe(false)
    expect(w.find('[aria-label="Start from an example"]').exists()).toBe(false)
  })
})
