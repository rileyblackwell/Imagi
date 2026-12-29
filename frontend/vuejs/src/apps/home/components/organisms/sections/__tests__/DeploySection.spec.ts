import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import DeploySection from '../DeploySection.vue'

const directives = { reveal: {} }

describe('DeploySection (step 02)', () => {
  const wrapper = () => mount(DeploySection, { global: { directives } })

  it('is step 02, with no coming soon label', () => {
    const w = wrapper()
    expect(w.find('.fm-step').text()).toContain('02')
    expect(w.find('.fm-step').text()).toContain('Deploy')
    expect(w.text()).not.toContain('Coming soon')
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

  it('shares one layout with Build: a centred head, a painted frame, then three columns', () => {
    const w = wrapper()
    expect(w.find('.fm-mid h2').exists()).toBe(true)
    expect(w.find('.fm-art').exists()).toBe(true)
    expect(w.findAll('.fm-cols > li')).toHaveLength(3)
  })
})
