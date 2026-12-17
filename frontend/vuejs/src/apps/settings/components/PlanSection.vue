<!-- Settings > Plan and usage: which plan you're on, when the server reports
     it (GET /v1/payments/usage/, via the usage store), what that plan gives
     you and the way to the pricing page; then how this week's building is
     tracking. Nothing is assumed when the plan isn't known: the card then
     only points to the plans. -->
<template>
  <SettingsSection id="settings-plan" title="Plan and usage" lede="What you're on, and how this week's building is going.">
    <div :class="[card, 'p-6 grid gap-5']">
      <div v-if="usage.loading && !usage.plan" role="status" aria-live="polite">
        <span class="sr-only">Loading your plan…</span>
        <div class="h-5 w-40 rounded-full bg-sl-chip-bg-hover animate-pulse motion-reduce:animate-none" aria-hidden="true"></div>
      </div>

      <div v-else-if="usage.plan" class="plan-current">
        <p class="m-0 text-[0.875rem] text-sl-muted">Your plan</p>
        <p class="m-0 mt-1 font-sl-display text-[1.5rem] font-bold tracking-[-0.02em] text-sl-text">{{ usage.plan.name }}</p>
        <p v-if="planLine" class="mt-2" :class="note" data-testid="plan-line">{{ planLine }}</p>
      </div>

      <p v-else class="m-0 text-[0.9375rem] text-sl-text">See plans and what each one includes.</p>

      <div>
        <router-link id="settings-plan-pricing" to="/payments/pricing" :class="outlineBtn">See plans</router-link>
      </div>
    </div>

    <div :class="[card, 'mt-5 p-6']">
      <h3 class="m-0 mb-4 text-[1rem] font-semibold text-sl-text">This week</h3>
      <UsageSummary />
    </div>
  </SettingsSection>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useUsageStore } from '@/shared/stores/usage'
import SettingsSection from './SettingsSection.vue'
import UsageSummary from './UsageSummary.vue'
import { card, outlineBtn, note } from '../styles'

const usage = useUsageStore()

// One plain line per plan, kept in step with the pricing page
// (payments/views/PricingView.vue). Building always uses the AI account the
// person connects, so no plan mentions an AI allowance.
const PLAN_LINES: Record<string, string> = {
  free: 'Free to build with your own AI account. Upgrade to put your apps online.',
  hobby: '$10 a month. Put up to 3 apps online.',
  pro: '$25 a month. Put up to 10 apps online.',
  max: '$100 a month. Put as many apps online as you like, with early access to new features.',
}

const planLine = computed(() => {
  const id = usage.plan?.id?.toLowerCase() ?? ''
  const key = Object.keys(PLAN_LINES).find((k) => id === k || id.startsWith(k + '_'))
  return key ? PLAN_LINES[key] : ''
})

onMounted(() => {
  usage.fetchUsage()
})
</script>
