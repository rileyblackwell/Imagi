import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import PlanSection from '../PlanSection.vue'
import { useUsageStore } from '@/shared/stores/usage'

describe('PlanSection', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  function mountWith(planId: string | null) {
    const usage = useUsageStore()
    vi.spyOn(usage, 'fetchUsage').mockResolvedValue(undefined as any)
    usage.plan = planId
      ? ({ id: planId, name: planId[0].toUpperCase() + planId.slice(1), maxActiveProjects: null, earlyAccess: false } as any)
      : null
    return mount(PlanSection, { global: { stubs: { 'router-link': { template: '<a><slot /></a>' } } } })
  }

  it('describes the Free plan without any AI allowance', async () => {
    const w = mountWith('free')
    await flushPromises()
    const line = w.get('[data-testid="plan-line"]').text()
    expect(line).toContain('your own AI account')
    expect(w.text()).not.toContain('$20')
    expect(w.text()).not.toContain('AI use this week')
  })

  it('names what each paid plan includes', async () => {
    expect(mountWith('hobby').get('[data-testid="plan-line"]').text()).toContain('$10 a month')
    expect(mountWith('pro').get('[data-testid="plan-line"]').text()).toContain('up to 10 apps')
    expect(mountWith('max_monthly').get('[data-testid="plan-line"]').text()).toContain('$100 a month')
  })

  it('shows no plan line for a plan it does not know', async () => {
    const w = mountWith('legacy')
    await flushPromises()
    expect(w.find('[data-testid="plan-line"]').exists()).toBe(false)
  })
})
