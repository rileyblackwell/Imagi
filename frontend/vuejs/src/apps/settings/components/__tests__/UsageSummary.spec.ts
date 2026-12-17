import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import UsageSummary from '../UsageSummary.vue'
import { useUsageStore } from '@/shared/stores/usage'

describe('UsageSummary', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  function mountWith(state: Partial<ReturnType<typeof useUsageStore>['$state']>) {
    const usage = useUsageStore()
    vi.spyOn(usage, 'fetchUsage').mockResolvedValue(undefined as any)
    Object.assign(usage, state)
    return mount(UsageSummary)
  }

  it('shows a dash and no bar while the weekly limit is unknown, never 0%', async () => {
    const w = mountWith({ weekly: null })
    await flushPromises()
    expect(w.get('[data-testid="usage-weekly-text"]').text()).toBe('—')
    expect(w.find('[role="progressbar"]').exists()).toBe(false)
  })

  it('draws the share of the weekly limit used', async () => {
    const w = mountWith({ weekly: { usedUsd: 5, limitUsd: 20, resetsAt: null } })
    await flushPromises()
    expect(w.get('[data-testid="usage-weekly-text"]').text()).toBe('25% used')
    expect(w.get('[role="progressbar"]').attributes('aria-valuenow')).toBe('25')
  })

  it('lists each AI account with its replies, and a plan that hit its limit', async () => {
    const w = mountWith({
      subscriptions: [
        { account: 'chatgpt', name: 'ChatGPT', connected: true, repliesSession: 1, repliesWeek: 12, limitReachedAt: '2026-12-17T20:00:00Z' },
      ],
    })
    await flushPromises()
    const row = w.get('.usage-summary__account').text()
    expect(row).toContain('ChatGPT')
    expect(row).toContain('limit reached')
    expect(row).toContain('1 reply in the last 5 hours, 12 replies this week')
    expect(row).toContain('hit its usage limit')
  })

  it('asks for an AI account when none is connected', async () => {
    const w = mountWith({ subscriptions: [] })
    await flushPromises()
    expect(w.text()).toContain('Connect ChatGPT')
  })
})
