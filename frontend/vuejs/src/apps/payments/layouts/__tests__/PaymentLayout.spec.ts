import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import PaymentLayout from '../PaymentLayout.vue'

describe('PaymentLayout', () => {
  it('puts the pricing and checkout pages on the Frame page theme', () => {
    const w = mount(PaymentLayout, {
      slots: { default: '<p class="inside">Plans</p>' },
      global: { stubs: { DefaultLayout: { template: '<div class="default"><slot /></div>' } } },
    })
    expect(w.classes()).toEqual(expect.arrayContaining(['spotlight', 'frame-page', 'payment-root']))
    expect(w.find('.inside').text()).toBe('Plans')
  })
})
