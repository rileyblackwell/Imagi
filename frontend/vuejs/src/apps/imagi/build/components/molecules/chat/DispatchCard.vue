<!--
  DispatchCard.vue — a thread, as the coordinator's chat shows it.

  One card per thread, and it is the WHOLE of what the coordinator says about
  that thread, from kickoff to sign-off. When the coordinator hands a job
  over, this card is the message: where the work stands, which job, a
  paragraph on what it is doing, and the way into the thread. When the work
  lands, the same card turns "complete" and the thread's own summary of what
  changed takes the place of that paragraph. Nothing arrives below as a
  second telling.

  It wears the Frame product panel (the home page's "ask" card): a flat
  surface with one hairline and a soft drop, the state as a dot and words
  (green when complete, the orange "needs you" chip when it waits on the
  user), the job in semibold, and a hairline-split foot ending on the "Go to
  thread" pill, always in the same place.

  The paragraph is folded away until asked for ("Details"). Two lines answer
  "is it done yet?", which is the question nearly every glance at this card
  is asking. Open one and it stays open, including through the flip to
  complete.

  A thread waiting on an answer shows its question whole, in the needs-you
  colour, but is not answered here: every question waits in one queue above
  the coordinator's composer, so the user works through them in one place.
  The card is the history; once answered it flips back to working.

  A stopped card carries the way back ("Try again") and the way out
  ("Discard", which frees what the run was holding). A run that died is never
  retried on its own — a failure that quietly restarts itself is a loop — so
  the reader decides.

  The status dot carries the state's colour — grey and breathing while it
  works, green when it lands, orange when it needs the user, red when it
  stopped — so a run of these can be scanned by colour alone.
-->
<template>
  <article
    class="iw-card relative flex w-full flex-col overflow-hidden text-left
      [transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),border-color_var(--iw-dur-3)_var(--iw-ease-out)]"
    :class="[
      'dispatch-card', `dispatch-card--${state.tone}`,
      { 'dispatch-card--question': isQuestion, 'dispatch-card--compact': compact },
      compact ? 'gap-1 px-3 pb-2 pt-2.5' : 'gap-1.5 px-4 pb-3 pt-3.5',
      CARD_TONE[state.tone],
    ]"
  >
    <!-- Desk: a finished job's card carries the thread's painted colour as a
         band along its top, so the result reads as that thread's, the same
         colour it wore in the In progress tray. -->
    <ThreadSwatch
      v-if="state.tone === 'done' && instance"
      :seed="seed"
      class="dispatch-card__band pointer-events-none absolute inset-x-0 top-0 h-1.5"
    />
    <!-- The ask panel's card: flat surface, one hairline, a soft drop. Where
         the thread stands leads (a dot and the words, or the orange chip when
         it needs the user), then the job, then what came of it; the foot is
         split off by a hairline and ends on the way into the thread. -->
    <!-- Where it stands. Working breathes a grey dot, complete is the
         panel's green, stopped is red, and a thread that needs the user
         wears the orange chip, the one orange thing in the chat. -->
    <!-- Desk: the thread's painted mark leads, so a card in the chat, its
         tile in the tray and its question in the queue all match. -->
    <p class="flex min-h-[22px] items-center gap-2">
      <ThreadSwatch
        :seed="seed"
        :class="['dispatch-card__mark', compact ? 'h-[18px] w-[18px] rounded-[6px]' : 'h-[22px] w-[22px] rounded-[7px]']"
      />
      <span :class="['dispatch-card__status', STATUS[state.tone]]">{{ state.label }}</span>
    </p>

    <!-- Which job, in the user's language: what is being done to the app is
         the subject of the card. Present in every state, since a result
         means nothing without the job it answers. It wraps: no clamp, no
         ellipsis. -->
    <p
      :class="[
        'dispatch-card__job font-semibold tracking-[-0.01em] text-sl-text [overflow-wrap:anywhere]',
        compact ? 'text-[14px] leading-[1.4]' : 'text-[15px] leading-[1.35]',
      ]"
    >{{ state.job }}</p>

    <!-- How the coordinator placed it, when that is more than "alongside
         everything else": what it starts after, what it is on hold for, or
         the thread it was forked from, with the coordinator's reason. Small
         and muted. -->
    <p
      v-if="plan"
      :class="[
        'dispatch-card__plan -mt-0.5 text-[13px] leading-[1.45] [overflow-wrap:anywhere]',
        plan.kind === 'blocked' ? 'text-sl-text' : 'text-sl-muted',
      ]"
    >
      {{ plan.text }}<span v-if="planReason"> · {{ planReason }}</span>
    </p>

    <!-- A question in full. It is answered in the queue above the
         composer, which is where every open question waits. -->
    <div v-if="isQuestion" class="flex flex-col gap-1">
      <!-- The question is the point of its card: the ask panel's 15px. -->
      <p
        class="dispatch-card__question whitespace-pre-wrap text-[15px] leading-[1.5] text-sl-text [overflow-wrap:anywhere]"
      >{{ state.result }}</p>
      <!-- Where to answer it, quietly. -->
      <p class="dispatch-card__hint text-[13px] leading-[1.4] text-sl-muted">Answer it in the queue below.</p>
    </div>

    <template v-else>
      <!-- The paragraph under the job: what it is doing while it runs, what
           came of it once it has. A stopped card shows it unfolded — it is
           short, and it is the part that says what did and did not land. -->
      <Transition
        enter-active-class="[transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-2)_var(--iw-ease-out)] motion-reduce:[transition:none] motion-reduce:[transform:none]"
        enter-from-class="-translate-y-[3px] opacity-0"
        leave-active-class="[transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-2)_var(--iw-ease-out)] motion-reduce:[transition:none] motion-reduce:[transform:none]"
        leave-to-class="-translate-y-[3px] opacity-0"
      >
        <p
          v-if="showResult"
          :id="bodyId"
          class="dispatch-card__result whitespace-pre-wrap text-[13.5px] leading-[1.55] text-sl-muted [overflow-wrap:anywhere]"
        >{{ state.result }}</p>
      </Transition>
    </template>

    <!-- The foot, split off by a hairline like a panel row. -->
    <!-- A job still under way is a quiet record here (the tray above shows
         it live), so its foot is a plain row with no hairline. -->
    <div
      :class="[
        'flex items-center justify-between gap-2',
        compact ? 'pt-0.5' : 'mt-1.5 border-t border-t-[color:var(--fm-panel-line)] pt-3',
      ]"
    >
      <!-- The retry, on a stopped card: the ink pill, because it is the one
           thing on the card the reader most needs to reach. -->
      <button
        v-if="retryable"
        type="button"
        class="dispatch-card__retry iw-btn iw-press"
        @click="emit('retry')"
      >
        Try again
      </button>
      <!-- The fold, named (and Discard beside a retry). Small and quiet — it
           is an offer, not the news. -->
      <button
        v-if="retryable"
        type="button"
        :class="['dispatch-card__discard', FOLD_BUTTON]"
        @click="emit('dismiss')"
      >
        Discard
      </button>
      <button
        v-else-if="expandable"
        type="button"
        :class="['dispatch-card__toggle', FOLD_BUTTON]"
        :aria-expanded="expanded"
        :aria-controls="bodyId"
        @click="expanded = !expanded"
      >
        {{ expanded ? 'Hide details' : 'Details' }}
        <i
          class="fas fa-chevron-down dispatch-card__caret text-[0.5625rem] [transition:transform_var(--iw-dur-3)_var(--iw-ease-out)] motion-reduce:[transition:none]"
          :class="{ 'rotate-180': expanded }"
          aria-hidden="true"
        ></i>
      </button>

      <!-- The way into the thread: the ask panel's hairline pill. Always at
           the right of the foot, so it is in the same place on every card. -->
      <button
        v-if="compact"
        type="button"
        :class="['dispatch-card__go ml-auto', FOLD_BUTTON]"
        @click="emit('open')"
      >
        Go to thread
      </button>
      <button
        v-else
        type="button"
        class="dispatch-card__go iw-btn iw-btn--quiet iw-press ml-auto"
        @click="emit('open')"
      >
        Go to thread
      </button>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { AgentInstance } from '../../../types/services'
import { isHeldThread } from '../../../stores/agentStore'
import { scheduleLine } from '../../../utils/threadSchedule'
import { threadArtSeed } from '../../../utils/threadArt'
import ThreadSwatch from '../sidebar/ThreadSwatch.vue'

/** The card per tone. Starting and scheduled work is drawn but not lit
 *  (a dashed hairline on the panel tint, no drop); discarded work recedes —
 *  it is a record, not news. The rest is the plain panel card. (`!` because
 *  .iw-card is a stylesheet rule that loads after the utilities.) */
const DRAWN = '!border-dashed !border-[color:var(--sl-line-strong)] !bg-[color:var(--fm-panel-tint)] !shadow-none !rounded-[14px]'
/** Desk: a job under way is a quiet record in the chat, since the In
 *  progress tray shows it live. Panel tint, no drop, a smaller radius. */
const QUIET = '!bg-[color:var(--fm-panel-tint)] !shadow-none !rounded-[14px]'
const CARD_TONE: Record<string, string> = {
  starting: DRAWN,
  scheduled: DRAWN,
  working: QUIET,
  asking: '',
  done: '',
  stopped: '',
  settled: 'opacity-70 hover:opacity-100',
}

/** Where it stands, as the panel's status line (styles/workspace.css): a
 *  dot and the words in the state's colour, or the orange chip when the
 *  thread needs the user. */
const STATUS: Record<string, string> = {
  starting: 'iw-status iw-status--drawn',
  scheduled: 'iw-status iw-status--drawn',
  working: 'iw-status iw-status--work',
  asking: 'iw-ask',
  done: 'iw-status iw-status--ok',
  stopped: 'iw-status iw-status--bad',
  settled: 'iw-status iw-status--muted',
}

/** The fold toggle and Discard: small, quiet text buttons. */
const FOLD_BUTTON =
  'inline-flex cursor-pointer items-center gap-1.5 rounded-iw-sm py-1 text-[13px] font-medium text-sl-muted [border:none] [transition:color_var(--iw-dur-2)_var(--iw-ease-out)] hover:text-sl-text focus-visible:shadow-iw-focus focus-visible:![outline:none]'

/** Ties each card's toggle to the paragraph it opens (aria-controls needs a
 *  document-unique id, and a chat holds many of these). */
let nextBodyId = 0

const props = withDefaults(defineProps<{
  /** The task's title from the transcript. The card names its job from the
   *  live instance; this is what it falls back to in the window before the
   *  store has loaded one, so a reloaded chat is never a blank card. */
  title: string
  /** The live thread behind this card, when the store knows about it. */
  instance?: AgentInstance | null
}>(), { instance: null })

const emit = defineEmits<{
  /** Go to this thread */
  (e: 'open'): void
  /** Run this failed thread again — the user's call, never the card's */
  (e: 'retry'): void
  /** Discard this stopped thread, freeing what its run was holding */
  (e: 'dismiss'): void
}>()

/**
 * The thread's own closing words, whole — its summary of the changes or the
 * question it stopped on. Never the clipped list-row preview: a question
 * missing its last clause cannot be answered, and a summary missing its last
 * sentence has failed at its one job. The preview is only the standby for a
 * DTO from before the summary field existed.
 */
function saidBy(instance: AgentInstance): string {
  return instance.lastAssistantSummary || instance.lastMessagePreview || ''
}

/** What a finished card says when the run signed off with nothing at all.
 *  "Thread complete" over an empty space tells the owner nothing about
 *  their own app, so the card always says something and points at the one
 *  place the answer is. */
const NO_SIGN_OFF = 'It finished without saying what it changed — open it to see the work.'

/** What a stopped card says when the run died before it said anything. The
 *  reason it stopped is in the coordinator's queue; this is what it means
 *  for the app, which is the part the owner needs to hear from the card. */
const NO_LAST_WORDS =
  'It stopped before it could say anything. Nothing it started has been added to the app.'

/** A question the thread asked without leaving its words behind (a DTO from
 *  before summaries were stored). The card still has to be answerable. */
const NO_QUESTION_TEXT = 'This thread needs an answer from you before it can carry on.'

/**
 * Where this thread stands, as the things the card renders: a tone (which
 * drives every colour on it), an icon for the rail node, the state in words,
 * and the paragraph under the job — what it is doing while live, what came
 * of it once done.
 *
 * A live run beats every stored status — a thread re-prompted after
 * finishing is working again whatever its last outcome was.
 */
const status = computed(() => {
  const instance = props.instance
  if (!instance) {
    return { tone: 'starting', icon: 'fas fa-hourglass-start', label: 'Working', result: '' }
  }
  if (instance.isProcessing) {
    return {
      tone: 'working',
      icon: '',
      label: 'Working',
      // What it is doing: the coordinator's overview of the job, three to
      // five plain sentences written for the owner at dispatch. Not the
      // agent's live status ("Editing project files…") — that says how it
      // is working, which is exactly the kind of detail this card keeps out.
      result: instance.overview,
    }
  }
  // Scheduled by the coordinator to start once other threads' work lands.
  // On hold (one of those stopped) is the user's to sort out, so it wears
  // the needs-you tone; plain waiting is drawn but not lit, like starting.
  if (isHeldThread(instance)) {
    return instance.schedule?.status === 'blocked'
      ? { tone: 'asking', icon: 'fas fa-pause', label: 'Waiting', result: instance.overview }
      : { tone: 'scheduled', icon: 'fas fa-link', label: 'Working', result: instance.overview }
  }
  switch (instance.reviewStatus) {
    case 'input':
      return {
        tone: 'asking',
        icon: 'fas fa-question',
        label: 'Waiting',
        // The thread stopped on ask_user, so its closing line is the
        // question itself.
        result: saidBy(instance) || NO_QUESTION_TEXT,
      }
    case 'ready':
      // One of several takes on a brief the user asked to compare. The only
      // state left where finished work waits on a decision.
      return {
        tone: 'asking',
        icon: 'fas fa-check',
        label: 'Waiting',
        result: saidBy(instance) || NO_SIGN_OFF,
      }
    case 'failed':
      return {
        tone: 'asking',
        icon: 'fas fa-exclamation',
        label: 'Waiting',
        // Whatever it managed to say before it died, shown whole: a
        // half-sentence is where the user finds out what did and did not
        // land.
        result: saidBy(instance) || NO_LAST_WORDS,
      }
    case 'accepted':
      return {
        tone: 'done',
        icon: 'fas fa-check',
        // Applied, not offered: the changes are in the app already.
        label: 'Finished',
        result: saidBy(instance) || NO_SIGN_OFF,
      }
    case 'dismissed':
      return { tone: 'done', icon: 'fas fa-xmark', label: 'Finished', result: '' }
    default:
      // Dispatched, run not yet fired. The overview is already known, so the
      // card reads the same as it will a moment later when the run starts.
      return { tone: 'starting', icon: 'fas fa-hourglass-start', label: 'Working', result: instance.overview }
  }
})

const bodyId = `dispatch-card-body-${nextBodyId++}`

/**
 * Whether the paragraph is open. Closed to begin with, the finished card
 * included: "Thread complete" over the job's name is the whole of what most
 * people need from a card they have scrolled back to. Once opened it stays
 * open, including through the flip from working to complete.
 */
const expanded = ref(false)

const state = computed(() => ({
  ...status.value,
  // What this thread is for, named the way the user would name it. The
  // title is the standby for the moment before the instance loads.
  job: props.instance?.brief || props.title || 'Thread',
}))

/** The schedule line, and the coordinator's reason beside it while the
 *  thread is held (once it runs, how it was placed is history). */
const plan = computed(() => scheduleLine(props.instance?.schedule))
const planReason = computed(() =>
  plan.value && plan.value.kind !== 'forked' ? props.instance?.schedule?.reason || '' : ''
)

/** Waiting on the user's answer: the card that asks rather than reports. */
const isQuestion = computed(
  () => !!props.instance && !props.instance.isProcessing && props.instance.reviewStatus === 'input'
)

/** What the thread's painted colour is picked from, keyed like its tile in
 *  the tray and its row on the Threads tab. */
const seed = computed(() => (props.instance ? threadArtSeed(props.instance) : null))

/** Under way (starting, working or lined up): drawn small, since the tray
 *  above carries it live and the chat only needs the record. */
const compact = computed(() => ['starting', 'working', 'scheduled'].includes(state.value.tone))

/** A run that died, and is not already running again. */
const retryable = computed(
  () => !!props.instance && !props.instance.isProcessing && props.instance.reviewStatus === 'failed'
)

/** Nothing to open when the run has said nothing yet: a discarded card, or
 *  a thread still starting on a dispatch that carried no overview. */
const expandable = computed(() => !!state.value.result && !isQuestion.value)

/** A stopped card shows what happened without a fold — the Try again button
 *  takes the fold's place, and the reader needs both. */
const showResult = computed(() => !!state.value.result && (retryable.value || expanded.value))

</script>

<style scoped>
/* Done. The flip from "working" to "complete" is the single moment this card
   exists to report, so it plays a one-shot settle rather than simply being
   repainted. Stays CSS: a scoped @keyframes name is hashed, so no utility can
   reference it. */
.dispatch-card--done {
  animation: done-settle var(--iw-dur-4) var(--iw-ease-spring) both;
}

@keyframes done-settle {
  0% { transform: scale(0.985); }
  45% { transform: scale(1.012); }
  100% { transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .dispatch-card--done {
    animation: none;
  }
}
</style>
