<!--
  ThreadCard.vue — one thread, the same everywhere it appears: in the
  coordinator's chat and on the Threads tab.

  Slim, and only three things: the title (what the thread is doing), a
  dropdown with the fuller description, and where it stands. A thread is
  Working (a ring painted in the site's dawn colours, turning), Failed (a red
  X, and Retry) or Finished (a green check that draws itself in). A thread
  paused on the user swaps the ring for an orange "!". The mark at the card's
  left is the whole status: there is no state word on the card and no tint
  behind it, so the card stays a plain, flat Frame panel (screen readers
  still hear the state).

  The whole card opens the thread; the title is the keyboard's way in.
-->
<template>
  <article
    :class="[
      'thread-card relative flex w-full flex-col overflow-hidden text-left cursor-pointer',
      `thread-card--${state}`,
      { 'thread-card--active': active, 'thread-card--open': expanded, 'thread-card--just-finished': justFinished },
    ]"
    :aria-current="active ? 'true' : undefined"
    @click="onCardClick"
  >
    <!-- The state's mark, the title, the markers that can sit beside it,
         and the dropdown -->
    <div class="flex min-h-9 items-center gap-3">
      <span class="sr-only thread-card__status">{{ label }}</span>
      <span
        :class="['thread-card__mark', `thread-card__mark--${state}`, { 'thread-card__mark--asks': asks }]"
        aria-hidden="true"
      >
        <svg v-if="state === 'finished'" viewBox="0 0 16 16" width="16" height="16">
          <path class="thread-card__check" d="M4.2 8.4l2.4 2.4 5.2-5.4" />
        </svg>
        <svg v-else-if="state === 'failed'" viewBox="0 0 16 16" width="16" height="16">
          <path d="M5.2 5.2l5.6 5.6M10.8 5.2l-5.6 5.6" />
        </svg>
        <svg v-else-if="asks" viewBox="0 0 16 16" width="16" height="16">
          <path d="M8 4.2v4.4M8 11.6v.1" />
        </svg>
        <span v-else class="thread-card__spinner"></span>
      </span>

      <!-- The title, then what the thread needs from the user: beside the
           title when both fit on the line, under it when they don't -->
      <div class="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1">
        <button
          type="button"
          class="thread-card__title min-w-0 [flex:1_1_auto] text-left text-[14.5px] font-semibold leading-[1.35] tracking-[-0.01em] text-sl-text
            line-clamp-2 [overflow-wrap:anywhere] bg-transparent [border:none] p-0 cursor-pointer
            rounded-[6px] focus-visible:![outline:none] focus-visible:shadow-iw-focus"
          @click.stop="emit('open')"
        >{{ title }}</button>
        <div v-if="waitsOnYou || action" class="thread-card__row2 flex min-w-0 max-w-full items-center gap-2.5">
          <span
            v-if="waitsOnYou"
            class="thread-card__waits min-w-0 truncate text-[13px] font-semibold text-[color:var(--fm-ask)]"
          >{{ waitsOnYou }}</span>
          <span
            v-if="meta"
            class="thread-card__meta shrink-0 text-[12.5px] tabular-nums text-sl-muted"
          >{{ meta }}</span>
          <button
            v-if="action"
            type="button"
            class="thread-card__action iw-press inline-flex h-7 items-center rounded-full px-3.5 text-[13px] font-semibold leading-none
              bg-[color:var(--fm-ink)] text-[color:var(--fm-on-ink)] [border:none] cursor-pointer
              [transition:opacity_var(--iw-dur-2)_var(--iw-ease-out)] hover:opacity-[0.86]
              focus-visible:![outline:none] focus-visible:shadow-iw-focus"
            @click.stop="emit('retry')"
          >{{ action }}</button>
        </div>
      </div>

      <!-- One of several parallel takes on the same brief -->
      <span
        v-if="badge"
        class="thread-card__badge shrink-0 px-2 rounded-full bg-sl-chip-bg text-sl-muted text-[12px] font-semibold leading-5 tabular-nums"
      >{{ badge }}</span>

      <!-- It finished while you were looking elsewhere -->
      <span
        v-if="unread"
        class="thread-card__unread shrink-0 w-[7px] h-[7px] rounded-full bg-[color:var(--fm-ink)]"
        title="Finished while you were away"
      ></span>

      <!-- The place's own note ("5m ago") -->
      <span
        v-if="meta && !waitsOnYou && !action"
        class="thread-card__meta shrink-0 text-[12.5px] tabular-nums text-sl-muted"
      >{{ meta }}</span>

      <button
        v-if="hasDetails"
        type="button"
        class="thread-card__toggle shrink-0 -ml-1.5 grid place-items-center w-7 h-7 rounded-full text-sl-muted bg-transparent [border:none] cursor-pointer
          [transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out)]
          hover:bg-sl-chip-bg hover:text-sl-text focus-visible:![outline:none] focus-visible:shadow-iw-focus"
        :aria-expanded="expanded"
        :aria-controls="detailsId"
        :aria-label="expanded ? 'Hide details' : 'Show details'"
        @click.stop="expanded = !expanded"
      >
        <i
          class="fas fa-chevron-down text-[10px] [transition:transform_var(--iw-dur-3)_var(--iw-ease-out)] motion-reduce:[transition:none]"
          :class="{ 'rotate-180': expanded }"
          aria-hidden="true"
        ></i>
      </button>
    </div>

    <!-- The dropdown: the fuller description of the work -->
    <FoldTransition>
      <div
        v-if="expanded && hasDetails"
        :id="detailsId"
        class="thread-card__details ml-9 pr-2 pt-1.5 pb-2"
        @click.stop
      >
        <p
          v-if="plan"
          class="thread-card__plan mb-1.5 text-[13.5px] font-medium leading-[1.5] text-sl-text [overflow-wrap:anywhere]"
        >{{ plan }}</p>
        <p
          v-if="description"
          class="thread-card__description whitespace-pre-wrap text-[14px] leading-[1.55] text-sl-muted [overflow-wrap:anywhere]"
        >{{ description }}</p>
        <p
          v-if="hint"
          class="thread-card__hint mt-1.5 text-[13px] leading-[1.45] text-sl-muted"
        >{{ hint }}</p>
        <div class="mt-2.5 flex items-center gap-4">
          <button type="button" :class="['thread-card__open', QUIET_BUTTON]" @click="emit('open')">
            Open thread
          </button>
          <button
            v-if="discardable"
            type="button"
            :class="['thread-card__discard', QUIET_BUTTON]"
            @click="emit('dismiss')"
          >
            Discard
          </button>
        </div>
      </div>
    </FoldTransition>

    <!-- Anything the place showing the card adds below it (the Threads
         tab's answer choices). -->
    <div v-if="$slots.default" class="thread-card__extra pb-2 pl-9 pr-2 pt-1.5 empty:hidden" @click.stop>
      <slot />
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, ref, useSlots, watch } from 'vue'
import type { AgentInstance } from '../../../types/services'
import FoldTransition from './FoldTransition.vue'
import {
  threadCardState,
  threadCardDescription,
  threadCardPlan,
  threadCardWaitsOnYou,
  THREAD_CARD_LABEL,
} from '../../../utils/threadCardState'
import { isHeldThread } from '../../../stores/agentStore'

const QUIET_BUTTON =
  'inline-flex cursor-pointer items-center rounded-iw-sm p-0 py-0.5 text-[13px] font-semibold text-sl-muted bg-transparent [border:none] ' +
  '[transition:color_var(--iw-dur-2)_var(--iw-ease-out)] hover:text-sl-text focus-visible:shadow-iw-focus focus-visible:![outline:none]'

/** Ties each card's dropdown to its toggle (aria-controls needs a
 *  document-unique id, and a page holds many of these). */
let nextDetailsId = 0

const props = withDefaults(defineProps<{
  /** The thread behind the card, once the store knows about it. */
  instance?: AgentInstance | null
  /** The title to fall back on before the instance has loaded. */
  fallbackTitle?: string
  /** The thread open beside it (Threads tab). */
  active?: boolean
  /** It finished while the user was elsewhere. */
  unread?: boolean
  /** "2/3" for one of several takes on one brief. */
  badge?: string
  /** A faint note at the right of the status row ("5m ago"). */
  meta?: string
}>(), { instance: null, fallbackTitle: '', active: false, unread: false, badge: '', meta: '' })

const emit = defineEmits<{
  (e: 'open'): void
  /** Run a failed thread again: the user's call, never the card's. */
  (e: 'retry'): void
  /** Discard a failed thread, freeing what its run was holding. */
  (e: 'dismiss'): void
}>()

const detailsId = `thread-card-details-${nextDetailsId++}`
const expanded = ref(false)

const state = computed(() => threadCardState(props.instance))
const label = computed(() => THREAD_CARD_LABEL[state.value])

/** The check pops and draws itself in only when a thread finishes while the
 *  card is on screen. A card that mounts already finished (opening the
 *  Threads tab, scrolling back up the chat) shows its check still, so a list
 *  of finished work doesn't flicker. */
const justFinished = ref(false)
watch(state, (next, prev) => {
  justFinished.value = next === 'finished' && prev !== 'finished'
})

const title = computed(() =>
  props.instance?.title || props.fallbackTitle || props.instance?.brief || 'Untitled thread'
)

const description = computed(() => threadCardDescription(props.instance))
const plan = computed(() => threadCardPlan(props.instance))
const hasDetails = computed(() => !!props.instance)

const action = computed(() => (state.value === 'failed' ? 'Retry' : ''))

const discardable = computed(() => state.value === 'failed')

/** Paused on the user while still working: a question, a pick, a hold. */
const waitsOnYou = computed(() => threadCardWaitsOnYou(props.instance))

/** The "!" takes the ring's place: a thread waiting on you isn't moving. */
const asks = computed(() => state.value === 'working' && !!waitsOnYou.value)

const slots = useSlots()

/** Where a question is answered: in the one queue, not on the card (unless
 *  the place showing the card answers it right there, in its slot). */
const hint = computed(() => {
  const instance = props.instance
  if (!instance || instance.isProcessing || isHeldThread(instance) || slots.default) return ''
  return instance.reviewStatus === 'input' ? 'Answer it in the questions above the message box.' : ''
})

/** A tap anywhere on the card opens the thread; its buttons do their own
 *  thing (they stop the click). */
function onCardClick() {
  emit('open')
}
</script>

<style scoped>
/* The card: a flat Frame panel with a hairline, as round as the chat's
   bubbles. --tc-hue, the colour of the state's mark, is set per state below. */
.thread-card {
  padding: 10px 10px 10px 16px;
  border: 1px solid var(--fm-panel-line);
  border-radius: 20px;
  background: var(--fm-panel);
  transition:
    border-color var(--iw-dur-3) var(--iw-ease-out),
    box-shadow var(--iw-dur-2) var(--iw-ease-out),
    opacity var(--iw-dur-2) var(--iw-ease-out);
}

.thread-card:hover {
  border-color: color-mix(in srgb, var(--fm-ink) 20%, transparent);
}

.thread-card--active,
.thread-card--active:hover {
  border-color: var(--fm-ink);
  box-shadow: inset 0 0 0 1px var(--fm-ink);
}

.thread-card--failed { --tc-hue: #d42c3c; }
.thread-card--finished { --tc-hue: #0f8a46; }

.dark .thread-card--failed { --tc-hue: #ff6b80; }
.dark .thread-card--finished { --tc-hue: #4fd18b; }

/* The state's mark at the left, always the same size: a pale disc in the
   state's colour with its glyph, or the painted ring while it works. */
.thread-card__mark {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 24px;
  height: 24px;
  border-radius: 999px;
  color: var(--tc-hue);
  background: color-mix(in srgb, var(--tc-hue) 14%, transparent);
}

.thread-card__mark--working { background: none; }

.thread-card__mark--asks {
  --tc-hue: var(--fm-ask);
  background: color-mix(in srgb, var(--tc-hue) 14%, transparent);
}

.thread-card__mark svg {
  fill: none;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.thread-card--just-finished .thread-card__mark--finished {
  animation: tc-pop var(--iw-dur-4) var(--iw-ease-spring) both;
}

.thread-card--just-finished .thread-card__check {
  stroke-dasharray: 14;
  stroke-dashoffset: 14;
  animation: tc-draw 420ms 160ms var(--iw-ease-out, ease-out) forwards;
}

/* Working: a ring cut from the dawn gradient (--iw-ring), fading out at its
   tail so the turn reads even at this size. */
.thread-card__spinner {
  width: 24px;
  height: 24px;
  border-radius: 999px;
  background: var(--iw-ring);
  -webkit-mask: radial-gradient(farthest-side, transparent calc(100% - 3px), #000 calc(100% - 2.5px));
  mask: radial-gradient(farthest-side, transparent calc(100% - 3px), #000 calc(100% - 2.5px));
  animation: tc-spin 1.4s linear infinite;
}

@keyframes tc-spin {
  to { transform: rotate(360deg); }
}

@keyframes tc-draw {
  to { stroke-dashoffset: 0; }
}

@keyframes tc-pop {
  0% { transform: scale(0.4); opacity: 0; }
  60% { transform: scale(1.12); opacity: 1; }
  100% { transform: none; }
}

/* Finished: the flip from working is the moment the card exists to report,
   so it settles once rather than simply repainting. */
.thread-card--just-finished {
  animation: tc-settle var(--iw-dur-4) var(--iw-ease-spring) both;
}

@keyframes tc-settle {
  0% { transform: scale(0.985); }
  45% { transform: scale(1.01); }
  100% { transform: none; }
}

.thread-card__unread {
  animation: tc-unread var(--iw-dur-3) var(--iw-ease-spring) both;
}

@keyframes tc-unread {
  from { opacity: 0; transform: scale(0.2); }
  to { opacity: 1; transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .thread-card--just-finished,
  .thread-card__unread,
  .thread-card--just-finished .thread-card__mark--finished,
  .thread-card__spinner { animation: none; }
  .thread-card--just-finished .thread-card__check { animation: none; stroke-dashoffset: 0; }
}
</style>
