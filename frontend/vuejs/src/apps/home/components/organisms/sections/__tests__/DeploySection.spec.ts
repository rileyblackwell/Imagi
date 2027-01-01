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
    expect(w.findAll('.fm-points h3').map((t) => t.text())).toEqual([
      'Runs on Railway',
      'Free to build, pay to deploy',
      'Bring a project in'
    ])
    expect(w.text()).not.toMatch(/\$\d/)
    expect(w.text()).toContain('Coming later. Import an app')
  })

  it('shares one layout with Build: a centred head, a painted frame, then three centred points', () => {
    const w = wrapper()
    expect(w.find('.fm-mid h2').exists()).toBe(true)
    expect(w.find('.fm-art').exists()).toBe(true)
    expect(w.findAll('.fm-points > li')).toHaveLength(3)
  })

  it('draws the app online as a frontend, a backend and Postgres, joined in that order', () => {
    const map = wrapper().find('.fm-map')
    expect(map.attributes('aria-hidden')).toBe('true')
    expect(map.findAll('.fm-map__node b').map((n) => n.text())).toEqual(['Frontend', 'Backend', 'Postgres'])
    expect(map.findAll('.fm-map__node .fm-panel__ok').every((n) => n.text() === 'Online')).toBe(true)
    expect(map.findAll('.fm-map__link')).toHaveLength(2)
    expect(map.text()).not.toContain('Monthly plan')
  })
})
