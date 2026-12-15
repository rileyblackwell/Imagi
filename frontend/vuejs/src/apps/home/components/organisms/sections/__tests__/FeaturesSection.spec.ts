import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import FeaturesSection from '../FeaturesSection.vue'

const stubs = { ProductShot: true, LineIcon: true }
const directives = { reveal: {} }

describe('FeaturesSection (step 01, Build)', () => {
  const wrapper = () => mount(FeaturesSection, { global: { stubs, directives } })

  it('is step 01, Build, and takes in creating a project', () => {
    const w = wrapper()
    expect(w.find('.sl-eyebrow').text()).toContain('01')
    expect(w.find('.sl-eyebrow').text()).toContain('Build')
    expect(w.find('h2').text()).toBe('Build your app')
    expect(w.findAll('.brief-step__title').map((t) => t.text())).toEqual([
      'What is your app?',
      'How does it work?',
      'Set the look'
    ])
  })

  it('shows the create form, the starter-design step and the workspace, in that order', () => {
    const srcs = wrapper().findAll('product-shot-stub').map((s) => s.attributes('src'))
    expect(srcs).toEqual([
      '/product/create-brief.webp',
      '/product/create-look.webp',
      '/product/build-workspace.webp'
    ])
  })
})
