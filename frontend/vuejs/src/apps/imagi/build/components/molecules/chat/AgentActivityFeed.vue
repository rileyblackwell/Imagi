<!--
  AgentActivityFeed.vue — what the agent is doing, step by step.

  The steps are the run's tool calls folded into the few a person would name
  (utils/activitySteps): "Looked through your project", "Updated your home
  page", not one line per file read. Live, this is the transcript's ticker:
  the step under way wears the live dot and new steps land under it. Once
  the run is over the whole thing folds into a single
  quiet line that says so, and opens again for anyone who wants to see how it
  was done.

  Every step is written for the person paying for the app rather than the one
  who would read the diff — "Updated your home page", not "Edited
  HomeView.vue" over a file path in monospace. That path used to sit beside
  each label and was the one thing on the screen its reader could not read.

  Steps arrive one at a time over SSE, so they enter as a group (each new line
  slides up into place rather than materialising), and the fold opens by
  animating its own height rather than snapping.
-->
<template>
  <!-- Nothing left to show once the omitted calls are taken out: no feed.
       Live, the steps are something the agent is saying, so they sit in its
       bubble; folded, they are one quiet line on the page. -->
  <component
    :is="streaming ? MessageBubble : 'div'"
    v-if="groups.length"
    :class="['activity-feed text-[14px] leading-[1.45]', streaming && '!max-w-none']"
  >
    <!-- Once the run is over the feed folds into a one-line summary -->
    <button
      v-if="!streaming"
      type="button"
      class="inline-flex items-center gap-[7px] rounded text-[13.5px] font-medium text-sl-muted hover:text-sl-text
        [transition:color_var(--iw-dur-2)_var(--iw-ease-out)] focus-visible:shadow-iw-focus focus-visible:![outline:none]"
      :aria-expanded="expanded"
      @click="expanded = !expanded"
    >
      <span>{{ foldLabel }}</span>
      <i
        class="fas fa-chevron-right text-[9px] [transition:transform_var(--iw-dur-3)_var(--iw-ease-inout)]"
        :class="{ 'rotate-90': expanded }"
        aria-hidden="true"
      ></i>
    </button>

    <!-- Streaming: the list is simply there, growing. Settled: it lives in a
         fold that opens to whatever height it needs. -->
    <!-- A step lands from below as the agent reports it, so the ticker reads
         as work accumulating rather than as text being rewritten. -->
    <TransitionGroup
      v-if="streaming"
      tag="ul"
      class="flex flex-col gap-2.5"
      aria-label="Agent activity"
      enter-active-class="[transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-out)]"
      enter-from-class="translate-y-1 opacity-0"
      move-class="[transition:transform_var(--iw-dur-3)_var(--iw-ease-out)]"
    >
      <li
        v-for="(step, index) in groups"
        :key="`${index}-${step.kind}`"
        class="flex items-start gap-[11px] min-w-0"
      >
        <span class="flex h-5 w-4 shrink-0 items-center justify-center">
          <!-- The step in progress wears the workspace's live dot
               (styles/workspace.css), sized to the check marks beside it. -->
          <span v-if="index === groups.length - 1" class="iw-live !h-[7px] !w-[7px]"></span>
          <!-- Steps done take the rail's green, like the plan's ticks. -->
          <i v-else class="fas fa-check text-[11px] text-sl-ok"></i>
        </span>
        <span :class="['min-w-0', index === groups.length - 1 ? 'font-medium text-sl-text' : 'text-sl-muted']">{{ step.label }}</span>
      </li>
    </TransitionGroup>

    <FoldTransition v-else>
      <ul v-if="expanded" class="mt-3 flex flex-col gap-2.5" aria-label="Agent activity">
        <li
          v-for="(step, index) in groups"
          :key="index"
          class="flex items-start gap-[11px] min-w-0"
        >
          <span class="flex h-5 w-4 shrink-0 items-center justify-center">
            <i class="fas fa-check text-[11px] text-sl-ok"></i>
          </span>
          <span class="min-w-0 text-sl-muted">{{ step.label }}</span>
        </li>
      </ul>
    </FoldTransition>
  </component>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { AgentActivityStep } from '@/apps/imagi/build/types/services'
import { groupActivity } from '@/apps/imagi/build/utils/activitySteps'
import MessageBubble from './MessageBubble.vue'
import FoldTransition from '@/apps/imagi/build/components/molecules/common/FoldTransition.vue'

const props = defineProps<{
  steps: AgentActivityStep[]
  streaming?: boolean
  /** Tool calls to leave out because something else on screen shows them */
  omit?: Set<string>
}>()

const expanded = ref(false)

/** The run's calls as the few steps a person would name. */
const groups = computed(() => groupActivity(props.steps, { omit: props.omit }))

/**
 * The one line this collapses to once the run is over. It does two jobs, and
 * both matter to someone who does not read code: it says the work is
 * finished (the fold appearing is the run ending), and it says what is
 * behind it, so opening the steps is an offer rather than a guess at a
 * caret.
 */
const foldLabel = computed(() => {
  if (expanded.value) return 'Hide the steps'
  const count = groups.value.length
  return `Finished in ${count} ${count === 1 ? 'step' : 'steps'}`
})
</script>
