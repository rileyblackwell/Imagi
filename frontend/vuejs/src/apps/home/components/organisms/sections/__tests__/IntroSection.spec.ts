import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import IntroSection from '../IntroSection.vue'

const directives = { reveal: {} }

describe('IntroSection (what Imagi is)', () => {
  const wrapper = () => mount(IntroSection, { global: { directives } })

  it('says who Imagi is for', () => {
    expect(wrapper().find('h2').text()).toBe('For anyone with an idea')
  })

  it('leads with free to build, open source and who it is made for', () => {
    const labels = wrapper().findAll('.fact__label').map((l) => l.text())
    expect(labels).toEqual(['To build', 'Source code', 'Made for'])
    const values = wrapper().findAll('.fact__value').map((v) => v.text())
    expect(values).toEqual(['Free', 'Open', 'Everyone, technical or not'])
    expect(wrapper().text()).toContain('MIT license')
  })
})
