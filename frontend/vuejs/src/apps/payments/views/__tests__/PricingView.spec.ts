import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))

// The backend's answer on whether checkout is on. Off (unreachable) unless a
// test says otherwise, so the default page sells nothing.
const api = vi.hoisted(() => ({
  getPlansConfig: vi.fn(),
  createCheckoutSession: vi.fn(),
  changePlan: vi.fn(),
}))
vi.mock('../../services/payment_service', () => ({
  default: function PaymentService() { return api },
}))

const auth = vi.hoisted(() => ({ isAuthenticated: false }))
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => auth }))

import PricingView from '../PricingView.vue'

const stubs = {
  PaymentLayout: { template: '<div class="layout"><slot /></div>' },
}

describe('PricingView (free to build, pay to deploy)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    push.mockClear()
    auth.isAuthenticated = false
    api.getPlansConfig.mockReset().mockRejectedValue(new Error('offline'))
    api.createCheckoutSession.mockReset()
    api.changePlan.mockReset()
  })

  const wrapper = () => mount(PricingView, { global: { stubs } })

  it('shows four plans: Free, then the $10, $25 and $100 deploy plans', () => {
    const w = wrapper()
    expect(w.findAll('.tier__name').map((n) => n.text())).toEqual(['Free', 'Hobby', 'Pro', 'Max'])
    const text = w.text()
    for (const price of ['$0', '$10', '$25', '$100']) expect(text).toContain(price)
  })

  it('keeps Free for building, with no deployments', () => {
    const free = wrapper().findAll('.tier')[0]
    expect(free.text()).toContain('No deployments')
    expect(free.find('button.tier__cta').attributes('disabled')).toBeUndefined()
  })

  it('names each paid plan on its button, never as coming soon, and keeps it disabled while checkout is off', () => {
    const w = wrapper()
    const paid = w.findAll('.tier').slice(1)
    expect(paid.map((card) => card.find('button.tier__cta').text())).toEqual(['Choose Hobby', 'Choose Pro', 'Choose Max'])
    for (const card of paid) expect(card.find('button.tier__cta').attributes('disabled')).toBeDefined()
    expect(w.text().toLowerCase()).not.toMatch(/coming soon|on sale yet|isn’t available yet|gemini/)
    expect(w.text()).not.toContain('Stripe')
  })

  it('marks Pro as the recommended plan', () => {
    const cards = wrapper().findAll('.tier')
    expect(cards[2].classes()).toContain('tier--featured')
    expect(cards[2].find('.tier__flag').text()).toBe('Recommended')
    expect(cards.filter((c) => c.classes().includes('tier--featured'))).toHaveLength(1)
    expect(cards[0].find('.tier__badge').exists()).toBe(false)
  })

  it('carries no coral light, gradient text or uppercase labels (the Frame look)', () => {
    const html = wrapper().html()
    for (const cls of ['sl-coral', 'sl-grad-text', 'sl-spot', 'sl-dots', 'sl-pip', 'uppercase']) {
      expect(html).not.toContain(cls)
    }
  })

  it('compares the plans side by side in an accessible table', () => {
    const table = wrapper().find('.compare table')
    expect(table.findAll('thead th[scope="col"]').map((t) => t.text())).toEqual(['Feature', 'Free', 'Hobby', 'Pro', 'Max'])
    const rows = table.findAll('tbody tr')
    const row = (label: string) =>
      rows.find((r) => r.find('th').text() === label)!.findAll('td').map((c) => c.text())
    expect(row('Apps you can deploy')).toEqual(['None', 'Up to 3', 'Up to 10', 'Unlimited'])
    expect(row('Compute included each month')).toEqual(['—', '$10', '$25', '$100'])
    expect(row('Early access to new features')).toEqual(['—', '—', '—', 'Yes'])
  })

  it('keeps the table roles, which its stacked phone layout would drop', () => {
    const table = wrapper().find('.compare table')
    expect(table.attributes('role')).toBe('table')
    expect(table.findAll('[role="columnheader"]')).toHaveLength(5)
    expect(table.findAll('tbody [role="row"] > [role="rowheader"]')).toHaveLength(6)
    expect(table.findAll('tbody [role="cell"]')).toHaveLength(24)
  })

  it('sends a signed-out visitor to sign up', async () => {
    const cta = wrapper().find('button#pricing-start-building')
    await cta.trigger('click')
    expect(push).toHaveBeenCalledWith({ path: '/auth/register' })
  })

  it('maintains an accessible h1 -> h2 -> h3 heading hierarchy', () => {
    const w = wrapper()
    expect(w.findAll('h2').map((h) => h.text())).toEqual(['Plans', 'Compare plans'])
    expect(w.find('h3.tier__name').text()).toBe('Free')
  })

  describe('with test-mode checkout switched on', () => {
    beforeEach(() => {
      api.getPlansConfig.mockResolvedValue({ plans: [], checkout: { enabled: true, test_mode: true } })
    })

    const ready = async () => {
      const w = wrapper()
      await flushPromises()
      return w
    }

    it('turns each paid card into a working Choose button and flags test mode', async () => {
      const w = await ready()
      const ctas = w.findAll('.tier').slice(1).map((c) => c.find('button.tier__cta'))
      expect(ctas.map((b) => b.text())).toEqual(['Choose Hobby', 'Choose Pro', 'Choose Max'])
      for (const b of ctas) expect(b.attributes('disabled')).toBeUndefined()
      expect(w.find('[data-testid="pricing-test-mode"]').text()).toContain('Test mode')
      expect(w.text()).not.toContain('nothing is charged today')
    })

    it('sends a signed-out visitor to sign in before checkout', async () => {
      const w = await ready()
      await w.find('button#pricing-hobby').trigger('click')
      expect(push).toHaveBeenCalledWith({ name: 'login', query: { redirect: '/payments/pricing' } })
      expect(api.createCheckoutSession).not.toHaveBeenCalled()
    })

    it("opens Stripe Checkout for the plan's price", async () => {
      auth.isAuthenticated = true
      api.createCheckoutSession.mockResolvedValue({ session_id: 'cs_test_1', checkout_url: 'https://checkout.stripe.com/c/pay/cs_test_1' })
      const assign = vi.fn()
      const original = window.location
      Object.defineProperty(window, 'location', { configurable: true, value: { ...original, assign } })
      try {
        const w = await ready()
        await w.find('button#pricing-pro').trigger('click')
        await flushPromises()
        expect(api.createCheckoutSession).toHaveBeenCalledWith({ lookup_key: 'pro_monthly' })
        expect(assign).toHaveBeenCalledWith('https://checkout.stripe.com/c/pay/cs_test_1')
      } finally {
        Object.defineProperty(window, 'location', { configurable: true, value: original })
      }
    })

    it('moves a subscriber to the new plan in place after they confirm', async () => {
      auth.isAuthenticated = true
      api.createCheckoutSession.mockRejectedValue(Object.assign(new Error('exists'), { code: 'subscription_exists' }))
      api.changePlan.mockResolvedValue({ status: 'updated', plan: 'max' })
      const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true)
      const w = await ready()
      await w.find('button#pricing-max').trigger('click')
      await flushPromises()
      expect(confirm).toHaveBeenCalled()
      expect(api.changePlan).toHaveBeenCalledWith('max_monthly')
      expect(push).toHaveBeenCalledWith({ path: '/payments/success', query: { changed: 'max' } })
      confirm.mockRestore()
    })

    it('shows the error when checkout cannot be opened', async () => {
      auth.isAuthenticated = true
      api.createCheckoutSession.mockRejectedValue(new Error("Paid plans aren't on sale yet."))
      const w = await ready()
      await w.find('button#pricing-hobby').trigger('click')
      await flushPromises()
      expect(w.find('[data-testid="pricing-checkout-error"]').text()).toBe("Paid plans aren't on sale yet.")
    })
  })
})
