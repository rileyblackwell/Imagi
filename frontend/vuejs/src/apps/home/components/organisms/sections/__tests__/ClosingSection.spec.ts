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
})
