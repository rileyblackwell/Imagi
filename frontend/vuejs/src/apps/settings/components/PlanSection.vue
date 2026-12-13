<!-- Settings > Plan: which plan you're on and this week's usage, when the
     server reports them (GET /v1/payments/usage/, via the usage store), and
     the way to the pricing page. Nothing is assumed when the plan isn't
     known: the card then only points to the plans. -->
<template>
  <SettingsSection id="settings-plan" title="Plan" lede="What you're on, and what each plan includes.">
    <div :class="[card, 'p-6 grid gap-5']">
      <div v-if="usage.loading && !usage.plan" role="status" aria-live="polite">
        <span class="sr-only">Loading your plan…</span>
        <div class="h-5 w-40 rounded-full bg-sl-chip-bg-hover animate-pulse motion-reduce:animate-none" aria-hidden="true"></div>
      </div>

      <div v-else-if="usage.plan" class="plan-current">
        <p class="m-0 text-[0.875rem] text-sl-muted">Your plan</p>
        <p class="m-0 mt-1 font-sl-display text-[1.5rem] font-bold tracking-[-0.02em] text-sl-text">{{ usage.plan.name }}</p>
        <p v-if="weeklyLine" class="mt-2" :class="note">{{ weeklyLine }}</p>
      </div>

      <p v-else class="m-0 text-[0.9375rem] text-sl-text">See plans and what each one includes.</p>

      <div>
        <router-link id="settings-plan-pricing" to="/payments/pricing" :class="outlineBtn">See plans</router-link>
      </div>
    </div>
  </SettingsSection>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useUsageStore, formatUsd, formatResetTime } from '@/shared/stores/usage'
import SettingsSection from './SettingsSection.vue'
import { card, outlineBtn, note } from '../styles'

const usage = useUsageStore()

const weeklyLine = computed(() => {
  const w = usage.weekly
  if (!w || w.usedUsd === null || w.limitUsd === null) return ''
  const reset = formatResetTime(w.resetsAt)
  const base = `${formatUsd(w.usedUsd)} of ${formatUsd(w.limitUsd)} of AI use this week.`
  return reset ? `${base} More frees up from ${reset}.` : base
})

onMounted(() => {
  usage.fetchUsage()
})
</script>
