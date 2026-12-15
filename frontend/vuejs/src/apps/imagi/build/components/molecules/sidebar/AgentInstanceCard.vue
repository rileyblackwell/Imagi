<!--
  AgentInstanceCard.vue — one thread, as the Threads tab shows it (Desk).

  The Desk design: every thread wears its own painted colour (ThreadSwatch),
  so a job is recognisable at a glance wherever it appears. A thread at work
  is a framed tile: the swatch, the job, one plain line on what it is doing,
  and a thin bar that moves while it runs (empty while it is lined up behind
  another thread). Steps stay out of sight; the thread itself holds them.
  A finished thread is a compact row: a small swatch, the job, the time.
-->
<template>
  <article
    :class="[
      'agent-card iw-surface group relative flex gap-3 cursor-pointer',
      compact
        ? 'agent-card--compact items-center px-3 py-2.5 border-t border-t-[color:var(--fm-panel-line)] first:border-t-transparent'
        : 'agent-card--tile items-start p-3 rounded-[18px] border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel)] [box-shadow:0_1px_2px_rgba(0,0,0,0.04),0_14px_34px_-20px_rgba(30,20,10,0.3)]',
      'focus-visible:![outline:none] focus-visible:[box-shadow:inset_0_0_0_2px_var(--sl-focus)]',
      '[transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),opacity_var(--iw-dur-2)_var(--iw-ease-out),box-shadow_var(--iw-dur-2)_var(--iw-ease-out)]',
      isArchived && 'opacity-[0.72] hover:opacity-100',
      isActive
        ? 'agent-card--active bg-[color:var(--fm-panel-tint)] [box-shadow:inset_0_0_0_2px_var(--fm-ink)]'
        : compact ? 'bg-transparent hover:bg-[color:var(--fm-panel-tint)]' : 'hover:bg-[color:var(--fm-panel-tint)]',
    ]"
    :style="{ '--stagger': `${Math.min(index, 8) * 45}ms` }"
    role="button"
    tabindex="0"
    :aria-current="isActive ? 'true' : undefined"
    @click="emit('select')"
    @keydown.enter.prevent="emit('select')"
    @keydown.space.prevent="emit('select')"
  >
    <ThreadSwatch
      :seed="threadArtSeed(instance)"
      :class="compact ? 'w-3.5 h-3.5 rounded-[4px]' : 'w-[2.125rem] h-[2.125rem] rounded-[10px]'"
    />

    <div class="flex-1 min-w-0">
      <!-- The job, the markers that can sit beside it, and when it last moved -->
      <div class="flex items-start gap-1.5">
        <h3 :class="[TITLE, compact && mode === 'finished' ? '!font-medium !text-sl-muted' : '']">{{ instance.title || 'Untitled thread' }}</h3>

        <!-- One of several parallel takes on the same brief -->
        <span
          v-if="variantCount && variantCount> 1"
          class="shrink-0 mt-[0.1875rem] px-1.5 rounded-full bg-sl-chip-bg text-sl-muted text-[0.6875rem] font-semibold leading-4 tabular-nums"
          :title="`Take ${variantIndex} of ${variantCount} on the same brief`"
        >{{ variantIndex }}/{{ variantCount }}</span>

        <!-- It finished while you were looking elsewhere -->
        <span
          v-if="instance.hasUnread"
          class="agent-card__unread shrink-0 w-[0.4375rem] h-[0.4375rem] mt-[0.4375rem] rounded-full bg-[color:var(--fm-ink)]"
          title="Finished while you were away"
        ></span>

        <span class="agent-card__time shrink-0 text-[0.75rem] leading-[22px] tabular-nums text-sl-faint">{{ relativeTime(instance.updatedAt) }}</span>
      </div>

      <template v-if="!compact">
        <!-- One plain line on what it is doing: no steps, no file names -->
        <p class="agent-card__line mt-0.5 truncate text-[0.8125rem] leading-[1.4] text-sl-muted">{{ line }}</p>

        <!-- The bar: moving while it runs, empty while it waits its turn -->
        <div
          v-if="mode === 'working'"
          :class="['agent-card__bar mt-2 h-1 rounded-full bg-sl-chip-bg overflow-hidden', held ? 'agent-card__bar--held' : '']"
          role="presentation"
        >
          <i v-if="!held" class="block h-full rounded-full bg-[color:var(--fm-ink)]"></i>
        </div>

        <!-- Ledger: what it came from and what is lined up behind it -->
        <p
          v-if="forkedFrom || queuedAfter > 0"
          class="mt-1.5 truncate text-[0.75rem] tabular-nums text-sl-faint"
        >
          <span v-if="forkedFrom">Started from {{ forkedFrom }}</span>
          <span v-if="forkedFrom && queuedAfter > 0"> · </span>
          <span v-if="queuedAfter > 0">{{ queuedAfter }} more lined up</span>
        </p>
      </template>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AgentInstance } from '../../../types/services'
import { threadMode, THREAD_MODE_LABEL, isHeldThread } from '../../../stores/agentStore'
import { threadArtSeed } from '../../../utils/threadArt'
import ThreadSwatch from './ThreadSwatch.vue'

const props = withDefaults(
  defineProps<{
    instance: AgentInstance
    isActive: boolean
    isArchived?: boolean
    /** Position in its list — drives the staggered entrance only */
    index?: number
    /** This take's place among parallel takes on one brief */
    variantIndex?: number
    variantCount?: number
    /** A finished thread: one compact row instead of a tile */
    compact?: boolean
  }>(),
  { index: 0, compact: false }
)

/**
 * Where this thread stands, in one of its three states (see threadMode):
 * Working, Waiting or Finished. The rail and the status line key off it.
 */
const mode = computed(() => threadMode(props.instance))
/** Lined up behind another thread: counted as working, not started yet. */
const held = computed(() => isHeldThread(props.instance))

/** The tile's one line, in the user's language. Desk shows outcomes, so a
 *  running thread says what it is working on, not which step it is on. */
const line = computed(() => {
  const i = props.instance
  if (held.value) {
    const first = i.schedule?.waits_on?.[0]?.title
    return first ? `Starts after ${first}` : 'Lined up, starts soon'
  }
  if (mode.value === 'working') return i.overview || i.brief || 'Working on it'
  if (mode.value === 'waiting') return i.lastMessagePreview || 'Needs your answer'
  return i.lastMessagePreview || THREAD_MODE_LABEL.finished
})

const TITLE = 'flex-1 min-w-0 truncate text-[0.875rem] font-semibold leading-[22px] text-sl-text'

/** The thread this one was forked from, by its job. */
const forkedFrom = computed(() => props.instance.schedule?.forked_from?.title || '')

/** Jobs the coordinator lined up on this thread behind the current one. */
const queuedAfter = computed(() => props.instance.schedule?.queued_after || 0)

const emit = defineEmits<{ (e: 'select'): void }>()

function relativeTime(iso: string): string {
  if (!iso) return ''
  const date = new Date(iso)
  const diff = Date.now() - date.getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  const days = Math.floor(hrs / 24)
  if (days < 7) return `${days}d ago`
  // Older than a week: a short date, the way the Projects page writes it
  // ("Nov 13"), with the year only when it isn't this year.
  const sameYear = date.getFullYear() === new Date().getFullYear()
  return date.toLocaleDateString(undefined, sameYear
    ? { month: 'short', day: 'numeric' }
    : { month: 'short', day: 'numeric', year: 'numeric' })
}
</script>

<style scoped>
.agent-card__unread {
  animation: unread-in var(--iw-dur-3) var(--iw-ease-spring) both;
}

@keyframes unread-in {
  from { opacity: 0; transform: scale(0.2); }
  to { opacity: 1; transform: none; }
}

/* The bar while a thread runs: a short ink stroke that keeps moving, so the
   tile reads as alive without claiming a percentage nobody knows. */
.agent-card__bar i {
  width: 38%;
  animation: bar-run 1.6s var(--iw-ease-out, ease-in-out) infinite;
}

@keyframes bar-run {
  from { transform: translateX(-100%); }
  to { transform: translateX(265%); }
}

@media (prefers-reduced-motion: reduce) {
  .agent-card__unread { animation: none; }
  .agent-card__bar i { animation: none; width: 55%; opacity: 0.55; }
}
</style>
