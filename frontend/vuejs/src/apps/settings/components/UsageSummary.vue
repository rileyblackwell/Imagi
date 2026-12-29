<!--
  UsageSummary.vue — how this week is going, in plain words.

  Imagi's own weekly limit as a bar (an em-dash and no bar while it isn't
  known, never 0%), then one row per AI account with the replies Imagi has
  counted on it. ChatGPT and Gemini don't tell apps how much of a plan is
  left, so those rows are counts, not bars. The workspace composer's usage
  panel says the same things; this is the roomier version for Settings and
  the workspace settings.
-->
<template>
  <div class="usage-summary grid gap-4" data-testid="usage-summary">
    <div>
      <div class="flex items-baseline justify-between gap-3">
        <p class="m-0 text-[0.875rem] font-semibold text-sl-text">Imagi weekly limit</p>
        <p class="m-0 text-[0.8125rem] font-medium tabular-nums text-sl-muted" data-testid="usage-weekly-text">{{ weeklyText }}</p>
      </div>
      <div
        v-if="usage.weeklyPercent !== null"
        class="mt-2 h-2 rounded-full bg-sl-chip-bg-hover overflow-hidden"
        role="progressbar"
        aria-label="Imagi weekly limit used"
        :aria-valuenow="usage.weeklyPercent"
        aria-valuemin="0"
        aria-valuemax="100"
      >
        <div
          class="h-full rounded-full"
          :class="usage.weeklyPercent >= 90 ? 'bg-[color:var(--day-coral)]' : '[background:var(--day-meter)]'"
          :style="{ width: `${usage.weeklyPercent}%` }"
        ></div>
      </div>
      <p v-if="resetText" class="m-0 mt-1.5 text-[0.8125rem] text-sl-muted">{{ resetText }}</p>
    </div>

    <div>
      <p class="m-0 text-[0.875rem] font-semibold text-sl-text">Your AI accounts</p>
      <p v-if="usage.subscriptions.length === 0" class="m-0 mt-1 text-[0.8125rem] leading-[1.5] text-sl-muted">
        Connect ChatGPT to see how your plan is tracking here.
      </p>
      <ul v-else class="m-0 mt-2 p-0 list-none grid gap-2">
        <li
          v-for="sub in usage.subscriptions"
          :key="sub.account"
          class="usage-summary__account flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1"
        >
          <span class="text-[0.875rem] text-sl-text">
            {{ sub.name }}
            <span class="text-sl-muted">· {{ status(sub) }}</span>
          </span>
          <span class="text-[0.8125rem] tabular-nums text-sl-muted">
            {{ replies(sub.repliesSession) }} in the last 5 hours, {{ replies(sub.repliesWeek) }} this week
          </span>
          <span v-if="sub.limitReachedAt" class="w-full text-[0.8125rem] text-sl-wait">{{ limitNote(sub) }}</span>
        </li>
      </ul>
      <p v-if="usage.subscriptions.length" class="m-0 mt-2 text-[0.75rem] leading-[1.5] text-sl-faint">
        These are Imagi's own counts. ChatGPT and Gemini don't share how much of a plan is left.
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { formatResetTime, useUsageStore, type SubscriptionUsage } from '@/shared/stores/usage'

const usage = useUsageStore()

const weeklyText = computed(() => {
  const w = usage.weekly
  if (w && w.usedUsd !== null && w.limitUsd === null) return 'Unlimited'
  return usage.weeklyPercent !== null ? `${usage.weeklyPercent}% used` : '—'
})

const resetText = computed(() => {
  const when = formatResetTime(usage.weekly?.resetsAt)
  return when ? `Some of it frees up at ${when}.` : ''
})

function replies(count: number): string {
  return `${count} ${count === 1 ? 'reply' : 'replies'}`
}

function status(sub: SubscriptionUsage): string {
  if (sub.limitReachedAt) return 'limit reached'
  return sub.connected ? 'connected' : 'not connected'
}

function limitNote(sub: SubscriptionUsage): string {
  const when = formatResetTime(sub.limitReachedAt)
  return `Your ${sub.name} plan hit its usage limit${when ? ` at ${when}` : ''}. It clears once a reply goes through again.`
}

onMounted(() => {
  if (!usage.loading) void usage.fetchUsage()
})
</script>
