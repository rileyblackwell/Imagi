<!--
  AgentInstanceCard.vue — one subagent, as a row in the Threads panel.

  The home page's panel rows: the thread's mark and job, then where it stands
  in the workspace's one status vocabulary (a grey breathing dot while it
  runs, the orange chip when it wants you, green once its work is in), then
  a quiet ledger line. Rows are split by hairlines.
-->
<template>
  <article
    :class="[
      'agent-card iw-surface group relative flex items-start gap-2.5 px-3.5 py-3 cursor-pointer',
      'border-t border-t-[color:var(--fm-panel-line)] first:border-t-transparent',
      'focus-visible:![outline:none] focus-visible:[box-shadow:inset_0_0_0_2px_var(--sl-focus)]',
      '[transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),opacity_var(--iw-dur-2)_var(--iw-ease-out),box-shadow_var(--iw-dur-2)_var(--iw-ease-out)]',
      isArchived && 'opacity-[0.72] hover:opacity-100',
      isActive
        ? 'agent-card--active bg-[color:var(--fm-panel-tint)] [box-shadow:inset_2px_0_0_var(--fm-ink)]'
        : 'bg-transparent hover:bg-[color:var(--fm-panel-tint)]',
    ]"
    :style="{ '--stagger': `${Math.min(index, 8) * 45}ms` }"
    role="button"
    tabindex="0"
    :aria-current="isActive ? 'true' : undefined"
    @click="emit('select')"
    @keydown.enter.prevent="emit('select')"
    @keydown.space.prevent="emit('select')"
  >
    <!-- A row in the Threads panel, the home page's panel rows: the thread's
         mark and job, a status line led by its dot, and a quiet ledger line.
         Rows are split by hairlines (the panel draws none above the first);
         hover tints the row, and the selected one keeps the tint with an ink
         edge for "you are here". -->
    <span class="iw-avatar iw-avatar--thread" aria-hidden="true"></span>

    <div class="flex-1 min-w-0">
      <!-- Name + the two markers that can sit beside it: a subagent gets a
           byline, not a filename. -->
      <div class="flex items-start gap-1.5">
        <h3 :class="TITLE">{{ instance.title || 'Untitled thread' }}</h3>

        <!-- One of several parallel takes on the same brief -->
        <span
          v-if="variantCount && variantCount> 1"
          class="shrink-0 mt-[0.1875rem] px-1.5 rounded-full bg-sl-chip-bg text-sl-muted text-[0.6875rem] font-semibold leading-4 tabular-nums"
          :title="`Take ${variantIndex} of ${variantCount} on the same brief`"
        >{{ variantIndex }}/{{ variantCount }}</span>

        <!-- A run finished while this instance was off-screen. It arrives
             with a small pop, so a card that gains one while you are looking
             at the list actually announces itself. -->
        <span
          v-if="instance.hasUnread"
          class="agent-card__unread shrink-0 w-[0.4375rem] h-[0.4375rem] mt-[0.4375rem] rounded-full bg-[color:var(--fm-ink)]"
          title="Agent finished while you were away"
        ></span>
      </div>

      <!-- Where this agent stands, led by its dot: green once its work is
           in, grey while it runs, red if it stopped, and the orange chip
           when it wants you. While a run is live this carries the agent's
           own words for what it is doing right now. -->
      <div class="mt-1 flex min-w-0">
        <span :class="['agent-card__status max-w-full', statusClass]">
          <span class="truncate">{{ status.label }}</span>
        </span>
      </div>

      <!-- Ledger line: where it came from on the schedule, what is lined up
           behind it, and when it last moved -->
      <div class="flex items-center gap-[0.3125rem] min-w-0 mt-1 text-[0.75rem] tabular-nums text-sl-faint">
        <template v-if="forkedFrom">
          <span class="inline-flex items-center gap-1 min-w-0" :title="`Started from the conversation of ${forkedFrom}`">
            <i class="fas fa-code-branch shrink-0 text-[0.5625rem]" aria-hidden="true"></i>
            <span class="truncate">{{ forkedFrom }}</span>
          </span>
          <span aria-hidden="true">·</span>
        </template>
        <template v-if="queuedAfter > 0">
          <span>{{ queuedAfter }} more lined up</span>
          <span aria-hidden="true">·</span>
        </template>
        <span class="shrink-0">{{ relativeTime(instance.updatedAt) }}</span>
      </div>
    </div>

    <!-- Open affordance: no per-card actions, because an agent's work ends by
         being added to the app or discarded from the main thread's queue —
         this only says the thread is readable. Quiet until hover: the row is
         clickable, but it does not advertise it. -->
    <i
      :class="[
        'fas fa-chevron-right shrink-0 self-center text-[0.5625rem] text-sl-faint [transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-2)_var(--iw-ease-out)]',
        isActive
          ? 'opacity-100 [transform:translateX(0)]'
          : 'opacity-0 [transform:translateX(-4px)] group-hover:opacity-100 group-hover:[transform:translateX(0)] group-focus-visible:opacity-100 group-focus-visible:[transform:translateX(0)]'
      ]"
      aria-hidden="true"
    ></i>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { AgentInstance } from '../../../types/services'
import { threadMode, THREAD_MODE_LABEL } from '../../../stores/agentStore'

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
  }>(),
  { index: 0 }
)

/**
 * Where this thread stands, in one of its three states (see threadMode):
 * Working, Waiting or Finished. The rail and the status line key off it.
 */
const mode = computed(() => threadMode(props.instance))
const status = computed(() => ({ state: mode.value, label: THREAD_MODE_LABEL[mode.value] }))

/*
  The status line, in the workspace's status vocabulary (workspace.css): a
  grey breathing dot while working, the orange chip when it waits on you, and
  green once it's finished.
*/
const statusClass = computed(() => {
  switch (mode.value) {
    case 'working':
      return 'iw-status iw-status--work !text-[0.8125rem] !font-medium'
    case 'waiting':
      return 'iw-ask'
    default:
      return 'iw-status iw-status--ok !text-[0.8125rem] !font-medium'
  }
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
  return date.toLocaleDateString()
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

@media (prefers-reduced-motion: reduce) {
  .agent-card__unread { animation: none; }
}
</style>
