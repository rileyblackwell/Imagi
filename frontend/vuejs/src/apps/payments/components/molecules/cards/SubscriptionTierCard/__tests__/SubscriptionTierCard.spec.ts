import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import SubscriptionTierCard from '../SubscriptionTierCard.vue'

const free = {
  name: 'Free',
  price: 0,
  cta: 'Start building',
  weeklyLimit: '$20 of usage per week',
  features: ['Unlimited projects'],
}

describe('SubscriptionTierCard', () => {
  it('shows the plan, its weekly allowance and its features', () => {
    const wrapper = mount(SubscriptionTierCard, { props: free })
    expect(wrapper.find('.tier__name').text()).toBe('Free')
    expect(wrapper.text()).toContain('$0')
    expect(wrapper.find('.tier__limits dd').text()).toBe('$20 of usage per week')
    expect(wrapper.text()).toContain('Unlimited projects')
  })

  it('can show another allowance, such as monthly compute', () => {
    const wrapper = mount(SubscriptionTierCard, {
      props: { name: 'Hobby', price: 10, limitLabel: 'Compute', limit: 'Up to $10 a month', features: ['Deploy up to 3 apps'] }
    })
    expect(wrapper.find('.tier__limits dt').text()).toBe('Compute')
    expect(wrapper.find('.tier__limits dd').text()).toBe('Up to $10 a month')
  })

  it('sets the allowance straight on the card, not on a painting', () => {
    const limits = mount(SubscriptionTierCard, { props: free }).find('.tier__limits')
    expect(limits.classes()).not.toContain('on-paint')
  })

  it('leaves the allowance out when a plan has none', () => {
    const wrapper = mount(SubscriptionTierCard, { props: { name: 'Pro', price: 25, features: ['Details coming soon'] } })
    expect(wrapper.find('.tier__limits').exists()).toBe(false)
  })

  it('shows a plan that is not on sale yet with a disabled button', async () => {
    const wrapper = mount(SubscriptionTierCard, { props: { ...free, cta: 'Coming soon', disabled: true } })
    const cta = wrapper.find('button.tier__cta')
    expect(cta.attributes('disabled')).toBeDefined()
    await cta.trigger('click')
    expect(wrapper.emitted('start')).toBeUndefined()
  })

  it('shows a quiet status tag and a tagline on a plan that is not featured', () => {
    const wrapper = mount(SubscriptionTierCard, { props: { ...free, badge: 'Available now', tagline: 'Try things out' } })
    expect(wrapper.find('.tier__badge').text()).toBe('Available now')
    expect(wrapper.find('.tier__flag').exists()).toBe(false)
    expect(wrapper.find('.tier__tagline').text()).toBe('Try things out')
  })

  it('shows the flag, not the tag, on the featured plan', () => {
    const wrapper = mount(SubscriptionTierCard, { props: { ...free, isPopular: true, flag: 'Recommended', badge: 'Available now' } })
    expect(wrapper.find('.tier__flag').text()).toBe('Recommended')
    expect(wrapper.find('.tier__badge').exists()).toBe(false)
  })

  it('edges the featured plan in ink with an ink button, and keeps the others quiet', () => {
    const featured = mount(SubscriptionTierCard, { props: { ...free, isPopular: true, flag: 'Recommended' } })
    expect(featured.classes()).toContain('tier--featured')
    expect(featured.find('button.tier__cta').classes()).not.toContain('btn--second')
    const quiet = mount(SubscriptionTierCard, { props: free })
    expect(quiet.classes()).not.toContain('tier--featured')
    expect(quiet.find('button.tier__cta').classes()).toContain('btn--second')
    expect(featured.html()).not.toMatch(/uppercase|sl-coral/)
  })

  it('emits start from its button', async () => {
    const wrapper = mount(SubscriptionTierCard, { props: free })
    const cta = wrapper.find('button.tier__cta')
    expect(cta.text()).toBe('Start building')
    await cta.trigger('click')
    expect(wrapper.emitted('start')).toHaveLength(1)
  })
})
