import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import FeaturesSection from '../FeaturesSection.vue'

const stubs = { ProductPanel: true }
const directives = { reveal: {} }

describe('FeaturesSection (step 01, Build)', () => {
  const wrapper = () => mount(FeaturesSection, { global: { stubs, directives } })

  it('is step 01, Build, and takes in creating a project', () => {
    const w = wrapper()
    expect(w.find('.fm-step').text()).toContain('01')
    expect(w.find('.fm-step').text()).toContain('Build')
    expect(w.find('h2').text()).toBe('Build your app')
    expect(w.find('.create-summary__title').text()).toBe('Start with a short brief')
    expect(w.findAll('.brief-step__title')).toHaveLength(0)
    expect(w.text()).not.toContain('See the look before it')
  })

  it('has three short workspace cards with no lists', () => {
    const w = wrapper()
    expect(w.findAll('.sl-card__title').map((t) => t.text())).toEqual([
      'You stay in charge',
      'Work keeps going',
      'Imagi tests like a person'
    ])
    expect(w.findAll('.sl-highlights')).toHaveLength(0)
  })

  it('shows the create form, then the workspace', () => {
    const srcs = wrapper().findAll('.fm-art > img').map((s) => s.attributes('src'))
    expect(srcs).toEqual([
      '/product/create-brief.webp',
      '/product/build-workspace.webp'
    ])
  })

  it('keeps the workspace caption and shows close-ups for the three points', () => {
    const w = wrapper()
    expect(w.find('figcaption').text()).toBe(
      'A real project mid-conversation: Ticker Insights, with one thread finished and one still working.'
    )
    expect(w.findAll('product-panel-stub').map((p) => p.attributes('kind'))).toEqual(['ask', 'threads', 'browser'])
  })
})
