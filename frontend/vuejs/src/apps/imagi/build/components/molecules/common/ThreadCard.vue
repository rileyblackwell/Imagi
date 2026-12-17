<!--
  ThreadCard.vue — one thread, the same everywhere it appears: in the
  coordinator's chat and on the Threads tab.

  Slim, and only three things: the title (what the thread is doing), a
  dropdown with the fuller description, and where it stands. A thread is
  Working (blue, a spinning ring), Failed (red, an X, and Retry) or Finished
  (green, a check that draws itself in). The mark sits at the card's left,
  the state's word sits in a tinted pill under the title, and the card picks
  up the same colour as a soft painted glow in its top corner, the Frame home
  page's painted light, so a run of cards can be read by colour alone. A
  working card also has a painted bar moving along its foot.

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
    <!-- Row 1: the state's mark, the title, the markers that can sit
         beside it, and the dropdown -->
    <div class="flex items-start gap-2">
      <span :class="['thread-card__mark', `thread-card__mark--${state}`]" aria-hidden="true">
        <svg v-if="state === 'finished'" viewBox="0 0 16 16" width="16" height="16">
          <path class="thread-card__check" d="M4.2 8.4l2.4 2.4 5.2-5.4" />
        </svg>
        <svg v-else-if="state === 'failed'" viewBox="0 0 16 16" width="16" height="16">
          <path d="M5.2 5.2l5.6 5.6M10.8 5.2l-5.6 5.6" />
        </svg>
        <svg v-else class="thread-card__spinner" viewBox="0 0 16 16" width="16" height="16">
          <circle class="thread-card__track" cx="8" cy="8" r="6" />
          <circle class="thread-card__arc" cx="8" cy="8" r="6" />
        </svg>
      </span>
      <button
        type="button"
        class="thread-card__title flex-1 min-w-0 text-left text-[14.5px] font-semibold leading-[1.35] tracking-[-0.01em] text-sl-text
          line-clamp-2 [overflow-wrap:anywhere] bg-transparent [border:none] p-0 cursor-pointer
          rounded-[6px] focus-visible:![outline:none] focus-visible:shadow-iw-focus"
        @click.stop="emit('open')"
      >{{ title }}</button>

      <!-- One of several parallel takes on the same brief -->
      <span
        v-if="badge"
        class="thread-card__badge shrink-0 mt-[2px] px-1.5 rounded-full bg-sl-chip-bg text-sl-muted text-[11px] font-semibold leading-4 tabular-nums"
      >{{ badge }}</span>

      <!-- It finished while you were looking elsewhere -->
      <span
        v-if="unread"
        class="thread-card__unread shrink-0 w-[7px] h-[7px] mt-[7px] rounded-full bg-[color:var(--fm-ink)]"
        title="Finished while you were away"
      ></span>

      <button
        v-if="hasDetails"
        type="button"
        class="thread-card__toggle shrink-0 -mr-1 -mt-0.5 grid place-items-center w-7 h-7 rounded-full text-sl-muted bg-transparent [border:none] cursor-pointer
          [transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out)]
          hover:bg-sl-chip-bg hover:text-sl-text focus-visible:![outline:none] focus-visible:shadow-iw-focus"
        :aria-expanded="expanded"
        :aria-controls="detailsId"
        :aria-label="expanded ? 'Hide details' : 'Show details'"
        @click.stop="expanded = !expanded"
      >
        <i
          class="fas fa-chevron-down text-[11px] [transition:transform_var(--iw-dur-3)_var(--iw-ease-out)] motion-reduce:[transition:none]"
          :class="{ 'rotate-180': expanded }"
          aria-hidden="true"
        ></i>
      </button>
    </div>

    <!-- Row 2: where it stands, a note when it is paused on the user, and
         Retry when it failed -->
    <div class="flex items-center gap-2 min-h-[26px] pl-7">
      <span :class="['thread-card__status', `thread-card__status--${state}`]">{{ label }}</span>
      <span
        v-if="waitsOnYou"
        class="thread-card__waits min-w-0 truncate text-[12px] font-semibold text-[color:var(--fm-ask)]"
      >{{ waitsOnYou }}</span>
      <button
        v-if="action"
        type="button"
        class="thread-card__action iw-press ml-auto inline-flex items-center rounded-full px-3 py-[5px] text-[12.5px] font-semibold leading-none
          bg-[color:var(--fm-ink)] text-[color:var(--fm-on-ink)] [border:none] cursor-pointer
          [transition:opacity_var(--iw-dur-2)_var(--iw-ease-out)] hover:opacity-[0.86]
          focus-visible:![outline:none] focus-visible:shadow-iw-focus"
        @click.stop="emit('retry')"
      >{{ action }}</button>
      <span
        v-else-if="meta"
        class="thread-card__meta ml-auto shrink-0 text-[12px] tabular-nums text-sl-faint"
      >{{ meta }}</span>
    </div>

    <!-- The dropdown: the fuller description of the work -->
    <FoldTransition>
      <div
        v-if="expanded && hasDetails"
        :id="detailsId"
        class="thread-card__details mt-1 ml-7 border-t border-t-[color:var(--fm-panel-line)] pt-2"
        @click.stop
      >
        <p
          v-if="plan"
          class="thread-card__plan mb-1 text-[12.5px] leading-[1.45] text-sl-muted [overflow-wrap:anywhere]"
        >{{ plan }}</p>
        <p
          v-if="description"
          class="thread-card__description whitespace-pre-wrap text-[13.5px] leading-[1.55] text-sl-muted [overflow-wrap:anywhere]"
        >{{ description }}</p>
        <p
          v-if="hint"
          class="thread-card__hint mt-1 text-[12.5px] leading-[1.4] text-sl-faint"
        >{{ hint }}</p>
        <div class="mt-1.5 flex items-center gap-3">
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
    <div v-if="$slots.default" class="thread-card__extra mt-1.5 pl-7" @click.stop>
      <slot />
    </div>

    <!-- Working: a painted bar along the foot that keeps moving -->
    <span v-if="state === 'working'" class="thread-card__bar" aria-hidden="true"><i></i></span>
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
  'inline-flex cursor-pointer items-center rounded-iw-sm p-0 py-0.5 text-[12.5px] font-semibold text-sl-muted bg-transparent [border:none] ' +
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
/* The card: the Frame panel (one hairline, a soft drop) with a painted glow
   in its top corner in the state's colour. --tc-glow and the pill colours
   are set per state below; dark mode lowers the light. */
.thread-card {
  --tc-glow: transparent;
  gap: 4px;
  padding: 10px 12px 9px;
  border: 1px solid var(--fm-panel-line);
  border-radius: 14px;
  background:
    radial-gradient(160px 90px at 100% 0%, var(--tc-glow), transparent 70%),
    var(--fm-panel);
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04), 0 10px 24px -18px rgba(30, 20, 10, 0.25);
  transition:
    border-color var(--iw-dur-3) var(--iw-ease-out),
    box-shadow var(--iw-dur-2) var(--iw-ease-out),
    opacity var(--iw-dur-2) var(--iw-ease-out);
}

.thread-card:hover {
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05), 0 14px 30px -18px rgba(30, 20, 10, 0.32);
}

.thread-card--active {
  box-shadow: inset 0 0 0 2px var(--fm-ink);
}

.thread-card--working { --tc-glow: rgba(158, 208, 255, 0.34); --tc-hue: #2f7bd6; }
.thread-card--failed { --tc-glow: rgba(255, 150, 150, 0.3); --tc-hue: #d42c3c; }
.thread-card--finished { --tc-glow: rgba(191, 232, 207, 0.6); --tc-hue: #0f8a46; }

:global(.dark) .thread-card--working { --tc-glow: rgba(90, 160, 230, 0.2); --tc-hue: #6cb2ff; }
:global(.dark) .thread-card--failed { --tc-glow: rgba(255, 107, 128, 0.16); --tc-hue: #ff6b80; }
:global(.dark) .thread-card--finished { --tc-glow: rgba(79, 209, 139, 0.14); --tc-hue: #4fd18b; }

/* The state's mark at the left: a spinning ring while it works, a red disc
   with an X when it failed, a green disc whose check draws itself in when
   it finishes. */
.thread-card__mark {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 20px;
  height: 20px;
  margin-top: 0.5px;
  border-radius: 999px;
  color: var(--tc-hue);
}

.thread-card__mark svg {
  fill: none;
  stroke: currentColor;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.thread-card__mark--failed,
.thread-card__mark--finished {
  background: var(--tc-hue);
  color: #fff;
}

.thread-card__mark--failed svg,
.thread-card__mark--finished svg {
  stroke-width: 2.2;
}

.thread-card--just-finished .thread-card__mark--finished {
  animation: tc-pop var(--iw-dur-4) var(--iw-ease-spring) both;
}

.thread-card--just-finished .thread-card__check {
  stroke-dasharray: 14;
  stroke-dashoffset: 14;
  animation: tc-draw 420ms 160ms var(--iw-ease-out, ease-out) forwards;
}

.thread-card__track {
  stroke-width: 2;
  opacity: 0.22;
}

.thread-card__arc {
  stroke-width: 2;
  stroke-dasharray: 12 40;
}

.thread-card__spinner {
  animation: tc-spin 0.9s linear infinite;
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

/* The status pill: the state's word on a tint of its colour. */
.thread-card__status {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.35;
  white-space: nowrap;
  background: color-mix(in srgb, var(--tc-hue) 12%, transparent);
  color: color-mix(in srgb, var(--tc-hue) 82%, var(--sl-text));
}

/* The working bar: painted, along the card's foot, always moving. */
.thread-card__bar {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 3px;
  overflow: hidden;
  background: color-mix(in srgb, var(--sl-chip-bg) 80%, transparent);
}

.thread-card__bar i {
  display: block;
  height: 100%;
  width: 45%;
  border-radius: 999px;
  background: linear-gradient(90deg, #ffb48f, #b9a8ff 50%, #9ed0ff);
  animation: tc-run 1.8s var(--iw-ease-out, ease-in-out) infinite;
}

@keyframes tc-run {
  from { transform: translateX(-100%); }
  to { transform: translateX(230%); }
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
  .thread-card__bar i { animation: none; width: 55%; opacity: 0.7; }
}
</style>
