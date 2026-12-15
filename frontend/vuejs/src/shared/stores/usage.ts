import { defineStore } from 'pinia'
import api from '@/shared/services/api'

/**
 * Plan usage store: the user's plan plus the weekly rolling usage window from
 * GET /api/v1/payments/usage/. Weekly is the only window there is.
 *
 * Usage is metered in dollars of model spend, not tokens — a pricier model or
 * a heavier reasoning effort draws the allowance down faster. This is the
 * workspace's only spend surface; there is no dollar balance to top up.
 *
 * All snake_case -> camelCase mapping happens here, and "absent means
 * unknown" is preserved: fields the backend did not report stay null and
 * must never render as 0.
 */

export interface UsageWindow {
  /** Dollars of usage inside the window; null = unknown, never "free" */
  usedUsd: number | null
  /** The plan's dollar allowance for this window; null = unknown */
  limitUsd: number | null
  /** When the oldest counted activity ages out (ISO); null while nothing counts */
  resetsAt: string | null
}

export interface UsagePlan {
  id: string
  name: string
  /** Active projects the plan allows; null = unlimited (or not reported) */
  maxActiveProjects: number | null
  /** Whether the plan gets features still in early access (the Max tiers) */
  earlyAccess: boolean
}

/** One entry of the plan registry (for showing what other plans allow).
 *  The weekly allowance is the only enforced figure — there is no monthly
 *  number and no session window. */
export interface UsagePlanLimits {
  id: string
  name: string
  weeklyUsd: number | null
}

/**
 * How one AI subscription (ChatGPT, Gemini, ...) is tracking in Imagi.
 *
 * ChatGPT and Gemini don't tell apps how much of a plan is used or when it
 * frees up, so these are Imagi's own counts of replies on the account, plus
 * when the plan last refused a reply for being at its limit.
 */
export interface SubscriptionUsage {
  account: string
  name: string
  /** Whether the person connected this account's plan to Imagi */
  connected: boolean
  /** Replies (agent runs) on the account in the last five hours */
  repliesSession: number
  /** Replies on the account in the last seven days */
  repliesWeek: number
  /** When the plan said it was at its limit (ISO); null while it isn't */
  limitReachedAt: string | null
}

interface UsageState {
  plan: UsagePlan | null
  plans: UsagePlanLimits[]
  weekly: UsageWindow | null
  /** Each AI subscription's usage in Imagi, in menu order */
  subscriptions: SubscriptionUsage[]
  loading: boolean
  error: string | null
}

function toNumber(value: any): number | null {
  return typeof value === 'number' && !isNaN(value) ? value : null
}

function toWindow(raw: any): UsageWindow | null {
  if (!raw || typeof raw !== 'object') return null
  return {
    usedUsd: toNumber(raw.used_usd),
    limitUsd: toNumber(raw.limit_usd),
    resetsAt: typeof raw.resets_at === 'string' ? raw.resets_at : null,
  }
}

/**
 * Dollar amount for meters and allowances. Whole dollars stay clean ($20),
 * and anything smaller keeps two decimals ($1.25) — but a nonzero amount
 * under a cent shows as "<$0.01" rather than rounding to $0.00, which would
 * read as "you've used nothing".
 */
export function formatUsd(amount: number): string {
  if (amount > 0 && amount < 0.01) return '<$0.01'
  if (Number.isInteger(amount)) return `$${amount}`
  return `$${amount.toFixed(2)}`
}

/** Human wording for a window's reset moment ("3:45 PM" / "Jul 24, 3:45 PM"). */
export function formatResetTime(iso: string | null | undefined): string | null {
  if (!iso) return null
  const date = new Date(iso)
  if (isNaN(date.getTime())) return null
  const time = date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  const today = new Date()
  const sameDay = date.getFullYear() === today.getFullYear()
    && date.getMonth() === today.getMonth()
    && date.getDate() === today.getDate()
  if (sameDay) return time
  return `${date.toLocaleDateString([], { month: 'short', day: 'numeric' })}, ${time}`
}

export const useUsageStore = defineStore('usage', {
  state: (): UsageState => ({
    plan: null,
    plans: [],
    weekly: null,
    subscriptions: [],
    loading: false,
    error: null,
  }),

  getters: {
    /** Percent of the weekly allowance used (0-100), null while unknown. */
    weeklyPercent(state): number | null {
      const w = state.weekly
      if (!w || w.usedUsd === null || w.limitUsd === null || w.limitUsd <= 0) return null
      return Math.min(100, Math.round((w.usedUsd / w.limitUsd) * 100))
    },

    /** The subscriptions whose plan said it is at its usage limit. */
    limitedSubscriptions(state): SubscriptionUsage[] {
      return state.subscriptions.filter(s => s.limitReachedAt !== null)
    },

    /** 'week' once the weekly allowance is spent, else null. Kept as a union
     *  rather than a boolean to mirror the backend's 'window' field. Unknown
     *  data never reports exhausted (absent means unknown, not over-limit). */
    exceededWindow(state): 'week' | null {
      const w = state.weekly
      const over = !!w && w.usedUsd !== null && w.limitUsd !== null
        && w.limitUsd > 0 && w.usedUsd >= w.limitUsd
      return over ? 'week' : null
    },
  },

  actions: {
    /** Whether the plan has room for another project, given how many the user
     *  has now. Unknown (plan not loaded yet) allows it: the server enforces
     *  the limit regardless, so never block creation on missing data. */
    canCreateProject(activeProjects: number): boolean {
      const limit = this.plan?.maxActiveProjects ?? null
      return limit === null || activeProjects < limit
    },

    /** Refresh plan + windows. Errors land in state.error (and the previous
     *  data stays — stale beats wrongly-zero); callers never need a catch. */
    async fetchUsage() {
      this.loading = true
      this.error = null
      try {
        const response = await api.get('/v1/payments/usage/')
        const data = response.data ?? {}
        this.plan = data.plan && data.plan.id
          ? {
              id: String(data.plan.id),
              name: String(data.plan.name ?? data.plan.id),
              maxActiveProjects: toNumber(data.plan.max_active_projects),
              earlyAccess: data.plan.early_access === true,
            }
          : null
        this.plans = Array.isArray(data.plans)
          ? data.plans.map((p: any): UsagePlanLimits => ({
              id: String(p?.id ?? ''),
              name: String(p?.name ?? p?.id ?? ''),
              weeklyUsd: toNumber(p?.weekly_usd),
            }))
          : []
        this.weekly = toWindow(data.windows?.weekly)
        this.subscriptions = Array.isArray(data.subscriptions)
          ? data.subscriptions
              .filter((r: any) => r && typeof r.name === 'string')
              .map((r: any): SubscriptionUsage => ({
                account: String(r.account ?? r.name),
                name: r.name,
                connected: r.connected === true,
                repliesSession: toNumber(r.replies_5h) ?? 0,
                repliesWeek: toNumber(r.replies_week) ?? 0,
                limitReachedAt: typeof r.limit_reached_at === 'string' ? r.limit_reached_at : null,
              }))
          : []
      } catch (error: any) {
        console.error('Error fetching usage status:', error)
        this.error = error?.message || 'Failed to fetch usage'
      } finally {
        this.loading = false
      }
    },
  },
})
