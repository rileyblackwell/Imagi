import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'

const apiMock = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }))
vi.mock('@/shared/services/api', () => ({
  default: apiMock,
}))

import { useUsageStore, formatUsd } from '@/shared/stores/usage'

// Free-plan allowance: $20/week. Weekly is the only window.
const WEEKLY = 20

describe('usage store exceededWindow', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    apiMock.get.mockReset()
  })

  it('is null while nothing is known (absent means unknown, not exhausted)', () => {
    const store = useUsageStore()
    expect(store.exceededWindow).toBeNull()

    store.weekly = { usedUsd: 0.5, limitUsd: null, resetsAt: null }
    expect(store.exceededWindow).toBeNull()
  })

  it('is null while under the allowance', () => {
    const store = useUsageStore()
    store.weekly = { usedUsd: 0.01, limitUsd: WEEKLY, resetsAt: null }
    expect(store.exceededWindow).toBeNull()
  })

  it('reports the weekly window once the allowance is spent', () => {
    const store = useUsageStore()
    store.weekly = { usedUsd: WEEKLY, limitUsd: WEEKLY, resetsAt: null }
    expect(store.exceededWindow).toBe('week')
  })

  it('stays exhausted past the allowance', () => {
    const store = useUsageStore()
    store.weekly = { usedUsd: WEEKLY + 0.01, limitUsd: WEEKLY, resetsAt: null }
    expect(store.exceededWindow).toBe('week')
  })
})

describe('usage store fetchUsage', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    apiMock.get.mockReset()
  })

  it('maps the dollar-denominated payload', async () => {
    apiMock.get.mockResolvedValue({
      data: {
        plan: { id: 'pro', name: 'Pro', max_active_projects: null, early_access: false },
        windows: {
          weekly: { used_usd: 2.5, limit_usd: 5, resets_at: '2026-07-25T12:00:00Z' },
        },
        plans: [
          { id: 'free', name: 'Free', weekly_usd: 10 },
        ],
      },
    })

    const store = useUsageStore()
    await store.fetchUsage()

    expect(store.plan).toEqual({
      id: 'pro', name: 'Pro', maxActiveProjects: null, earlyAccess: false,
    })
    expect(store.weekly).toEqual({
      usedUsd: 2.5, limitUsd: 5, resetsAt: '2026-07-25T12:00:00Z',
    })
    expect(store.weeklyPercent).toBe(50)
    expect(store.plans[0].weeklyUsd).toBe(10)
  })

  it('treats a token-denominated payload as unknown rather than dollars', async () => {
    // A backend still on the old contract sends used/limit, not used_usd —
    // reading those as dollars would be wrong by orders of magnitude, so the
    // dollar-suffixed keys must be the only ones that count.
    apiMock.get.mockResolvedValue({
      data: {
        plan: { id: 'free', name: 'Free' },
        windows: { weekly: { used: 2_000_000, limit: 2_000_000, resets_at: null } },
      },
    })

    const store = useUsageStore()
    await store.fetchUsage()

    expect(store.weekly).toEqual({ usedUsd: null, limitUsd: null, resetsAt: null })
    expect(store.weeklyPercent).toBeNull()
    expect(store.exceededWindow).toBeNull()
  })
})

describe('usage store plan perks', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    apiMock.get.mockReset()
  })

  it("maps each AI subscription's usage", async () => {
    apiMock.get.mockResolvedValue({
      data: {
        plan: { id: 'free', name: 'Free' },
        windows: { weekly: { used_usd: 1, limit_usd: 20, resets_at: null } },
        subscriptions: [
          { account: 'chatgpt', name: 'ChatGPT', connected: true, replies_5h: 4, replies_week: 12,
            limit_reached_at: '2026-12-15T20:00:00+00:00' },
          { account: 'claude', name: 'Claude', connected: false, replies_5h: null, replies_week: 3,
            limit_reached_at: null },
          { bogus: true },
        ],
      },
    })
    const store = useUsageStore()
    await store.fetchUsage()
    expect(store.subscriptions).toEqual([
      { account: 'chatgpt', name: 'ChatGPT', connected: true, repliesSession: 4, repliesWeek: 12,
        limitReachedAt: '2026-12-15T20:00:00+00:00' },
      { account: 'claude', name: 'Claude', connected: false, repliesSession: 0, repliesWeek: 3,
        limitReachedAt: null },
    ])
    expect(store.limitedSubscriptions.map(s => s.account)).toEqual(['chatgpt'])
  })

  it('has no subscriptions when the server sends none', async () => {
    apiMock.get.mockResolvedValue({ data: { plan: { id: 'free', name: 'Free' } } })
    const store = useUsageStore()
    await store.fetchUsage()
    expect(store.subscriptions).toEqual([])
  })

  it('maps the project limit and early access', async () => {
    apiMock.get.mockResolvedValue({
      data: { plan: { id: 'max_5x', name: 'Max (5x)', max_active_projects: null, early_access: true } },
    })
    const store = useUsageStore()
    await store.fetchUsage()
    expect(store.plan?.earlyAccess).toBe(true)
    expect(store.plan?.maxActiveProjects).toBeNull()
  })

  it('stops Free at one project', async () => {
    apiMock.get.mockResolvedValue({
      data: { plan: { id: 'free', name: 'Free', max_active_projects: 1, early_access: false } },
    })
    const store = useUsageStore()
    await store.fetchUsage()
    expect(store.canCreateProject(0)).toBe(true)
    expect(store.canCreateProject(1)).toBe(false)
    expect(store.canCreateProject(3)).toBe(false)
  })

  it('never blocks creation before the plan is known', () => {
    const store = useUsageStore()
    expect(store.canCreateProject(5)).toBe(true)
  })

  it('lets an unlimited Free plan create projects and never reports exhaustion', async () => {
    apiMock.get.mockResolvedValue({
      data: {
        plan: { id: 'free', name: 'Free', max_active_projects: null, early_access: false },
        windows: { weekly: { used_usd: 30, limit_usd: null, resets_at: null } },
      },
    })
    const store = useUsageStore()
    await store.fetchUsage()
    expect(store.canCreateProject(10)).toBe(true)
    expect(store.weeklyPercent).toBeNull()
    expect(store.exceededWindow).toBeNull()
  })

  it('reads a missing early_access as no early access', async () => {
    apiMock.get.mockResolvedValue({ data: { plan: { id: 'pro', name: 'Pro' } } })
    const store = useUsageStore()
    await store.fetchUsage()
    expect(store.plan?.earlyAccess).toBe(false)
    expect(store.canCreateProject(10)).toBe(true)
  })
})

describe('formatUsd', () => {
  it('keeps whole dollars clean and cents precise', () => {
    expect(formatUsd(20)).toBe('$20')
    expect(formatUsd(1.25)).toBe('$1.25')
    expect(formatUsd(0)).toBe('$0')
  })

  it('never rounds a nonzero amount down to zero', () => {
    // "$0.00" would read as "you have used nothing".
    expect(formatUsd(0.0004)).toBe('<$0.01')
  })
})
