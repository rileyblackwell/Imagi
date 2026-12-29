<!--
  AgentPlanChecklist.vue — the agent's plan, ticking itself off.

  The list is written once and then re-graded as the run proceeds: pending →
  in progress → completed. Because the same row changes state under the user's
  eye, the interesting motion here is not entrance but transition — the marker
  swaps with a small pop, and the text settles into (or fades out of) its new
  weight rather than switching between two different-looking rows.
-->
<template>
  <ul class="flex flex-col gap-2.5" aria-label="Agent plan">
    <li
      v-for="(step, index) in steps"
      :key="index"
      class="flex items-start gap-[11px] min-w-0 text-[14px] leading-[1.45]"
    >
      <span class="flex h-5 w-4 shrink-0 items-center justify-center">
        <!-- Keyed on the status so each grade change plays its own pop
             instead of one icon silently becoming another. -->
        <Transition
          mode="out-in"
          enter-active-class="[transition:opacity_var(--iw-dur-1)_var(--iw-ease-out),transform_var(--iw-dur-2)_var(--iw-ease-spring)]"
          enter-from-class="scale-[0.4] opacity-0"
          leave-active-class="[transition:opacity_var(--iw-dur-1)_var(--iw-ease-out),transform_var(--iw-dur-1)_var(--iw-ease-out)]"
          leave-to-class="scale-[0.6] opacity-0"
        >
          <!-- The live steps' marks: a green tick, the working dot, an empty
               ring. -->
          <i
            v-if="step.status === 'completed'"
            key="done"
            class="fas fa-check text-[11px] text-sl-ok"
          ></i>
          <span
            v-else-if="step.status === 'in_progress'"
            key="running"
            class="iw-live !h-[7px] !w-[7px]"
          ></span>
          <span
            v-else
            key="pending"
            class="w-[7px] h-[7px] rounded-full border border-[color:var(--sl-line-strong)]"
          ></span>
        </Transition>
      </span>
      <!-- The row the agent is on brightens, and finished rows recede — both
           over the same interval, so the plan reads as one thing being
           re-graded. -->
      <span
        class="min-w-0 break-words [transition:color_var(--iw-dur-3)_var(--iw-ease-out)]"
        :class="stepTextClass(step)"
      >{{ step.step }}</span>
    </li>
  </ul>
</template>

<script setup lang="ts">
import type { AgentPlanStep } from '@/apps/imagi/build/types/services'

defineProps<{
  steps: AgentPlanStep[]
}>()

function stepTextClass(step: AgentPlanStep): string {
  if (step.status === 'completed') return 'text-sl-muted'
  if (step.status === 'in_progress') return 'font-medium text-sl-text'
  return 'text-sl-muted'
}
</script>
