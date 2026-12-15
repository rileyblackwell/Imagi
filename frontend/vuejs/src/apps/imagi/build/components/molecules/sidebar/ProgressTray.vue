<!--
  ProgressTray.vue — the Desk's "In progress" tray, pinned at the top of the
  coordinator.

  Every job the coordinator handed out and that is not done yet sits here as
  a small framed tile: the thread's painted colour (ThreadSwatch), its
  job in the user's words, and where it stands. Jobs that need the user come
  first, then the ones being worked on, then the ones lined up. A tap opens
  that thread. When nothing is going on, the tray is not drawn at all, so an
  idle coordinator is just the conversation.

  Only outcomes and decisions show here. Steps, tests, retries and
  checkpoints stay in the thread.
-->
<template>
  <section
    v-if="tiles.length > 0"
    class="progress-tray shrink-0 px-3 pb-2 pt-3"
    aria-label="In progress"
  >
    <div class="flex items-center gap-2 px-1 pb-2">
      <span class="iw-label">In progress</span>
      <span
        class="progress-tray__count min-w-[1.25rem] rounded-full bg-sl-chip-bg px-1.5 text-center text-[12px] font-semibold tabular-nums leading-[1.25rem] text-sl-muted"
      >{{ tiles.length }}</span>
    </div>

    <!-- A row of tiles that scrolls sideways and snaps, so four jobs fit a
         phone as well as a wide pane. -->
    <ul
      class="progress-tray__row -mx-3 flex snap-x snap-mandatory gap-2 overflow-x-auto px-3 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
    >
      <li
        v-for="tile in tiles"
        :key="tile.id"
        class="w-[168px] shrink-0 snap-start"
      >
        <button
          type="button"
          class="progress-tile iw-card iw-press flex h-full w-full flex-col overflow-hidden !rounded-[14px] text-left
            focus-visible:![outline:none] focus-visible:shadow-iw-focus"
          :class="`progress-tile--${tile.tone}`"
          :title="tile.job"
          @click="emit('open', tile.id)"
        >
          <!-- The thread's painted colour: how it is told apart at a glance,
               here, in the chat and on the Threads tab. -->
          <ThreadSwatch :seed="tile.seed" class="progress-tile__art h-7 w-full" />
          <span class="flex flex-1 flex-col gap-2 px-3 pb-3 pt-2.5">
            <span
              class="progress-tile__job line-clamp-2 text-[13.5px] font-semibold leading-[1.35] text-sl-text [overflow-wrap:anywhere]"
            >{{ tile.job }}</span>
            <span class="mt-auto">
              <span :class="['progress-tile__status', STATUS_CLASS[tile.tone]]">{{ tile.label }}</span>
            </span>
          </span>
          <!-- A thin bar along the foot while a run is going: it moves, it
               does not count, because nothing here knows how far along a
               run is. -->
          <span
            v-if="tile.tone === 'working'"
            class="progress-tile__bar relative block h-[3px] w-full overflow-hidden bg-[color:var(--fm-panel-tint)]"
            aria-hidden="true"
          ></span>
        </button>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { isHeldThread } from '../../../stores/agentStore'
import { threadArtSeed } from '../../../utils/threadArt'
import ThreadSwatch from './ThreadSwatch.vue'
import type { AgentInstance } from '../../../types/services'

/** Where a tile stands. Asking and stopped need the user; working is a live
 *  run; next is lined up behind other work. */
export type TileTone = 'asking' | 'stopped' | 'working' | 'next'

const STATUS_CLASS: Record<TileTone, string> = {
  asking: 'iw-ask',
  stopped: 'iw-status iw-status--bad',
  working: 'iw-status iw-status--work',
  next: 'iw-status iw-status--drawn',
}

/** Needs you first, then working, then lined up. */
const ORDER: Record<TileTone, number> = { asking: 0, stopped: 1, working: 2, next: 3 }

const props = defineProps<{
  /** The coordinator's open threads (the store's activeAgentInstances). */
  threads: AgentInstance[]
}>()

const emit = defineEmits<{
  /** Open this thread, by its conversation id */
  (e: 'open', conversationId: number): void
}>()

function toneOf(instance: AgentInstance): { tone: TileTone; label: string } {
  // A live run beats every stored status.
  if (instance.isProcessing) return { tone: 'working', label: 'Working' }
  if (isHeldThread(instance)) {
    return instance.schedule?.status === 'blocked'
      ? { tone: 'stopped', label: 'Waiting' }
      : { tone: 'next', label: 'Up next' }
  }
  switch (instance.reviewStatus) {
    case 'input':
      return { tone: 'asking', label: 'Needs your answer' }
    case 'ready':
      return { tone: 'asking', label: 'Pick one' }
    case 'failed':
      return { tone: 'stopped', label: 'Stopped' }
    default:
      // Dispatched and about to start.
      return { tone: 'working', label: 'Working' }
  }
}

const tiles = computed(() =>
  props.threads
    // A thread the server has not given an id yet has nothing to open.
    .filter((instance): instance is AgentInstance & { conversationId: number } =>
      instance.conversationId !== null)
    .map((instance, index) => ({
      id: instance.conversationId,
      job: instance.brief || instance.title || 'Thread',
      seed: threadArtSeed(instance),
      index,
      ...toneOf(instance),
    }))
    // Stable within a group: the store already lists newest first.
    .sort((a, b) => ORDER[a.tone] - ORDER[b.tone] || a.index - b.index)
)
</script>

<style scoped>
/* The bar's moving stroke: a short ink-soft segment sliding along the foot. */
.progress-tile__bar::after {
  content: '';
  position: absolute;
  inset: 0 auto 0 0;
  width: 40%;
  border-radius: 9999px;
  background: var(--sl-muted);
  opacity: 0.55;
  animation: progress-tile-slide 1.6s var(--iw-ease-out) infinite;
}

@keyframes progress-tile-slide {
  from { transform: translateX(-100%); }
  to { transform: translateX(250%); }
}

@media (prefers-reduced-motion: reduce) {
  .progress-tile__bar::after { animation: none; width: 100%; opacity: 0.25; }
}
</style>
