<!--
  WorkspaceViewSwitcher.vue — the phone's three views of the workspace.

  On a phone there is room for one thing at a time, so the workspace is three
  views side by side and this is how you move between them: the coordinator
  (the chat you build in), the threads it has started, and the preview of your
  app. It sits in a strip just under the top bar, the first thing in each
  view, so it stays in one place whichever view is showing. `stretch` makes
  it fill that strip, each choice taking the width of its word and a share of
  the room left over, so the pane's own buttons fit beside it on one row.

  It holds no state of its own. Which view is showing is derived from the two
  facts the workspace already keeps (which pane the sidebar shows, and whether
  the sidebar is open), and choosing a view goes back through the same writers,
  so the switcher and the desktop layout can never disagree.
-->
<template>
  <div
    class="ws-views switch"
    :class="{ 'switch--fill': stretch }"
    role="group"
    aria-label="Workspace view"
  >
    <button
      v-for="v in views"
      :key="v.id"
      type="button"
      :aria-pressed="current === v.id"
      class="ws-view"
      @click="emit('select', v.id)"
    >
      {{ v.label }}
      <span
        v-if="v.count"
        class="ws-view-count inline-flex items-center justify-center min-w-[1rem] h-4 px-1 rounded-full bg-[color:var(--sl-text)] text-[color:var(--sl-bg)] text-[0.625rem] font-semibold tabular-nums leading-none [[aria-pressed=true]>&]:bg-[color:var(--sl-bg)] [[aria-pressed=true]>&]:text-[color:var(--sl-text)]"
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
    /** Errors in the app that wait for you to say whether to fix them. */
    previewCount?: number
    /** Fill the width it is given, the three choices sharing it. */
    stretch?: boolean
  }>(),
  { coordinatorCount: 0, threadsCount: 0, previewCount: 0, stretch: false }
)

const emit = defineEmits<{ (e: 'select', view: WorkspaceView): void }>()

const views = computed(() => [
  { id: 'coordinator' as const, label: 'Coordinator', count: props.coordinatorCount },
  { id: 'threads' as const, label: 'Threads', count: props.threadsCount },
  { id: 'preview' as const, label: 'Preview', count: props.previewCount },
])
</script>
