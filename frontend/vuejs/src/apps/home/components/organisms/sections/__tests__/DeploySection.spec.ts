import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import DeploySection from '../DeploySection.vue'

const stubs = { StatusBadge: { props: ['label'], template: '<span class="badge-stub">{{ label }}</span>' } }
const directives = { reveal: {} }

describe('DeploySection (step 03)', () => {
  const wrapper = () => mount(DeploySection, { global: { stubs, directives } })

  it('is step 03, labelled coming soon', () => {
    const w = wrapper()
    expect(w.find('.sl-eyebrow').text()).toContain('03')
    expect(w.find('.sl-eyebrow').text()).toContain('Deploy')
    expect(w.find('.badge-stub').text()).toBe('Coming soon')
  })

  it('says deploying is still being built', () => {
    expect(wrapper().find('.sl-lede').text()).toContain('Deploying from Imagi is being built now.')
  })

  it('names hosting, pricing and importing, with no prices yet', () => {
    const w = wrapper()
    expect(w.findAll('.deploy-step__title').map((t) => t.text())).toEqual([
      'Runs on Railway',
      'Free to build, pay to deploy',
      'Bring a project in'
    ])
    expect(w.text()).not.toMatch(/\$\d/)
  })
})
