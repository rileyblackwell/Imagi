<!--
  WorkspaceViewSwitcher.vue — the phone's three views of the workspace.

  On a phone there is room for one thing at a time, so the workspace is three
  views side by side and this is how you move between them: the coordinator
  (the chat you build in), the threads it has started, and the preview of your
  app. It sits in a strip just under the top bar, the first thing in each
  view, so it stays in one place whichever view is showing. `stretch` makes
  it fill that strip, with the three choices sharing the width. On the two
  panes the strip also carries the pane's own buttons at its right end, and
  `snug` lets the choices size to their words so all of it fits one row.

  It holds no state of its own. Which view is showing is derived from the two
  facts the workspace already keeps (which pane the sidebar shows, and whether
  the sidebar is open), and choosing a view goes back through the same writers,
  so the switcher and the desktop layout can never disagree.
-->
<template>
  <div
    class="ws-views items-center gap-0.5 p-0.5 rounded-full border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel)]"
    :class="stretch ? 'flex w-full' : 'inline-flex'"
    role="group"
    aria-label="Workspace view"
  >
    <button
      v-for="v in views"
      :key="v.id"
      type="button"
      :aria-pressed="current === v.id"
      :class="[
        'ws-view iw-press inline-flex items-center justify-center gap-1 h-8 min-[400px]:px-3 rounded-full text-[0.8125rem] font-medium whitespace-nowrap cursor-pointer',
        snug ? 'px-2' : 'px-2.5',
        stretch && (snug ? 'flex-auto min-w-0' : 'flex-1 min-w-0'),
        '[transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out)]',
        'focus-visible:![outline:none] focus-visible:[box-shadow:var(--iw-focus-ring)]',
        current === v.id
          ? 'bg-[color:var(--fm-ink)] text-[color:var(--fm-on-ink)]'
          : 'text-sl-muted hover:text-sl-text',
      ]"
      @click="emit('select', v.id)"
    >
      {{ v.label }}
      <span
        v-if="v.count"
        :class="[
          'ws-view-count inline-flex items-center justify-center min-w-[1rem] h-4 px-1 rounded-full text-[0.625rem] font-semibold tabular-nums leading-none',
          current === v.id
            ? 'bg-[color:var(--fm-on-ink)] text-[color:var(--fm-ink)]'
            : 'bg-[color:var(--fm-ink)] text-[color:var(--fm-on-ink)]',
        ]"
      >{{ v.count }}</span>
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

export type WorkspaceView = 'coordinator' | 'threads' | 'preview'

const props = withDefaults(
  defineProps<{
    current: WorkspaceView
    /** Something in the coordinator waits on you (a thread reporting back). */
    coordinatorCount?: number
    /** Threads working right now. */
    threadsCount?: number
    /** Fill the width it is given, the three choices sharing it. */
    stretch?: boolean
    /**
     * It shares its row with other controls (the panes' settings and memory
     * buttons), so there is less width to go round: each choice takes the
     * width of its own word first and only the room left over is shared out,
     * rather than three equal thirds that "Coordinator" would overflow.
     */
    snug?: boolean
  }>(),
  { coordinatorCount: 0, threadsCount: 0, stretch: false, snug: false }
)

const emit = defineEmits<{ (e: 'select', view: WorkspaceView): void }>()

const views = computed(() => [
  { id: 'coordinator' as const, label: 'Coordinator', count: props.coordinatorCount },
  { id: 'threads' as const, label: 'Threads', count: props.threadsCount },
  { id: 'preview' as const, label: 'Preview', count: 0 },
])
</script>
