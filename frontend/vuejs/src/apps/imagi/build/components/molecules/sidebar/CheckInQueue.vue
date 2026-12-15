<!--
  CheckInQueue.vue — what the coordinator needs the user to answer.

  Threads never interrupt the user. When one needs something only the user
  can give, it lands here, above the coordinator's composer, and the user
  works through the pile one card at a time (FIFO) so they stay
  single-threaded.

  Only asks queue: a thread's question, or a pick between takes on a brief
  the user asked to compare. A thread that finished or stopped is reported on
  its own card in the coordinator chat, which turns complete (or stopped,
  with Try again) in place and stays there as history, so nothing about it
  waits here to be cleared.

  It is the home page's "ask" panel made real: the thread's mark and job, the
  orange "Needs your answer" chip, the question at 15px, and an ink pill
  beside a hairline one. Parallel takes carry the n/m marker.
-->
<template>
  <div v-if="queue.length> 0" class="mb-2">
    <!-- Queue depth: only worth showing once something is waiting behind.
         A panel title: sentence case, muted, with its count. -->
    <div v-if="queue.length> 1" class="queue-head flex items-center gap-2 px-1 pb-2">
      <span class="iw-label">Waiting on you</span>
      <span
        class="queue-head__count min-w-[1.25rem] rounded-full bg-sl-chip-bg px-1.5 text-center text-[12px] font-semibold tabular-nums leading-[1.25rem] text-sl-muted"
      >{{ queue.length }}</span>
    </div>

    <!-- The pile: layers behind the card stand for the check-ins queued after
         this one, so the depth is a thing you see rather than a number.

         Two hairline layers (::before, ::after) peek out below the card. Both
         are always drawn and revealed by opacity rather than created by the
         state — a pseudo-element that springs into existence cannot be
         transitioned, and the pile gaining a layer should look like
         something sliding under the card. The second layer only shows once
         three or more are queued: it would be a lie about the depth
         otherwise. -->
    <div
      :class="[
        'relative [transition:padding-bottom_var(--iw-dur-3)_var(--iw-ease-out)]',
        LAYER_BEFORE,
        LAYER_AFTER,
        queue.length > 1 ? 'pb-[0.3125rem] before:opacity-100 before:[transform:none]' : 'pb-0 before:opacity-0 before:[transform:translateY(-0.25rem)]',
        queue.length > 2 ? 'after:opacity-100 after:[transform:none]' : 'after:opacity-0 after:[transform:translateY(-0.25rem)]'
      ]"
    >
      <!-- The home page's "ask" panel, for real: the thread's mark and job,
           the orange "Needs your answer" chip, the question at 15px, and the
           answer as an ink pill beside a hairline one. -->
      <article
        :key="current.id"
        class="check-in iw-card iw-surface relative z-[2] p-4"
      >
        <!-- Who is asking: the thread's mark, its job, and the chip -->
        <div class="flex items-start gap-2">
          <!-- The thread's painted colour, the same one it wears in the
               In progress tray and on its card in the chat. -->
          <span :class="['check-in__mark iw-art-mark', threadArtClass(current.task.id)]" aria-hidden="true"></span>
          <div class="flex min-w-0 flex-1 flex-wrap items-center gap-x-2 gap-y-1.5">
            <!-- The job keeps the byline it has on its card in the chat. It
                 wraps rather than clipping: a name cut off mid-word in a
                 sidebar is how two threads end up looking like the same one. -->
            <h3
              class="check-in__title min-w-0 text-[14px] font-semibold leading-[22px] text-sl-text [overflow-wrap:anywhere]"
            >{{ jobName }}</h3>
            <!-- One of several parallel takes on the same brief: say so, or
                 accepting the first one looks like the only option. -->
            <span
              v-if="siblingCount> 1"
              class="shrink-0 rounded-full bg-sl-chip-bg px-1.5 text-[12px] font-semibold leading-5 tabular-nums text-sl-muted"
              :title="`Take ${siblingIndex} of ${siblingCount} on the same brief`"
            >{{ siblingIndex }}/{{ siblingCount }}</span>
            <span class="iw-ask ml-auto">{{ kindLabel }}</span>
          </div>
          <button
            type="button"
            title="Open this thread"
            aria-label="Open this thread"
            class="check-in__open iw-press -mr-1 inline-flex h-[22px] w-[22px] shrink-0 items-center justify-center rounded-full text-sl-faint
              hover:bg-sl-chip-bg hover:text-sl-text
              [transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-1)_var(--iw-ease-out)]
              focus-visible:![outline:none] focus-visible:shadow-iw-focus"
            @click="emit('view', current)"
          >
            <i class="fas fa-arrow-up-right-from-square text-[10px]"></i>
          </button>
        </div>

        <!-- Body: the question, or the take's sign-off. Shown whole —
             a question with its end clipped off cannot be answered, and a
             four-to-six-sentence account of what changed in someone's app is
             the part of this card worth reading. The server caps bodies at
             2000 chars, so a runaway card cannot happen. -->
        <p
          v-if="current.body"
          class="check-in__text mt-3 break-words"
          :class="current.kind === 'question' ? 'text-[15px] leading-[1.5] text-sl-text' : 'text-[13.5px] leading-[1.55] text-sl-muted'"
        >
          {{ current.body }}
        </p>

        <!-- A question is answered in place: the answer restarts the thread
             in the background, so the user never leaves this thread. -->
        <div v-if="current.kind === 'question'" class="mt-1">
          <!-- One-tap answers and a sketch, when the thread offered them -->
          <QuestionChoices
            v-if="current.options?.length || current.visual"
            :options="current.options || []"
            :visual="current.visual || ''"
            class="mb-3"
            @pick="emit('answer', current, $event)"
          />
          <!-- An inset field: the panel tint and a hairline that deepens as
               you click in, so nothing shifts by a pixel. -->
          <textarea
            ref="answerInput"
            v-model="answer"
            rows="2"
            :placeholder="current.options?.length ? 'Or type your own answer…' : 'Answer to send back…'"
            class="mt-2 w-full resize-none rounded-[10px] border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel-tint)] px-3 py-2 text-[13px] max-md:text-base leading-[1.5] text-sl-text placeholder:text-sl-faint
              [outline:none] [transition:border-color_var(--iw-dur-2)_var(--iw-ease-out)]
              focus:border-sl-line-strong"
            @keydown.enter.exact.prevent="sendAnswer"
          ></textarea>
          <div class="mt-2.5 flex items-center gap-2">
            <button
              type="button"
              :disabled="!answer.trim()"
              class="iw-btn iw-press"
              @click="sendAnswer"
            >
              Send answer
            </button>
            <!-- Only worth offering when there is a card to move behind -->
            <button
              v-if="queue.length > 1"
              type="button"
              title="Move this to the back of the queue"
              class="iw-btn iw-btn--quiet iw-press"
              @click="emit('later', current)"
            >
              Later
            </button>
          </div>
        </div>

        <!-- One of several takes on a brief the user asked to compare: the
             only place finished work waits on a choice. A solo thread
             applies its own work and never gets here. -->
        <div v-else class="mt-3.5 flex items-center gap-2">
          <button
            type="button"
            :disabled="busy"
            class="iw-btn iw-press"
            @click="emit('accept', current)"
          >
            <i v-if="busy" class="fas fa-circle-notch fa-spin text-[10px]"></i>
            <span v-else>Use this one</span>
          </button>
          <button
            type="button"
            :disabled="busy"
            class="iw-btn iw-btn--quiet iw-press"
            @click="emit('dismiss', current)"
          >
            Discard
          </button>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import QuestionChoices from '../chat/QuestionChoices.vue'
import { threadArtClass } from '../../../utils/threadArt'
import type { CheckInDto } from '../../../types/services'

const props = defineProps<{
  queue: CheckInDto[]
  /** An accept/dismiss is in flight for the current card */
  busy?: boolean
}>()

const emit = defineEmits<{
  (e: 'accept', checkIn: CheckInDto): void
  (e: 'dismiss', checkIn: CheckInDto): void
  /** Answer a subagent's question — restarts it in the background */
  (e: 'answer', checkIn: CheckInDto, answer: string): void
  /** Put this card off: it moves to the back of the queue */
  (e: 'later', checkIn: CheckInDto): void
  /** Open the thread */
  (e: 'view', checkIn: CheckInDto): void
}>()

/* The pile's two layers, drawn as the stack's ::before and ::after: the
   panel's surface and hairline, peeking out below the card. */
const LAYER_BEFORE =
  "before:content-[''] before:absolute before:left-2 before:right-2 before:bottom-[0.0625rem] before:z-[1] before:h-2.5 " +
  'before:border before:border-[color:var(--fm-panel-line)] before:[border-top:none] before:rounded-b-[14px] before:bg-[color:var(--fm-panel)] ' +
  'before:[transition:opacity_var(--iw-dur-3)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-out)]'
const LAYER_AFTER =
  "after:content-[''] after:absolute after:left-4 after:right-4 after:-bottom-0.5 after:z-0 after:h-2.5 " +
  'after:border after:border-[color:var(--fm-panel-line)] after:[border-top:none] after:rounded-b-[14px] after:bg-[color:var(--fm-panel)] ' +
  'after:[transition:opacity_var(--iw-dur-3)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-out)]'

const answer = ref('')
const answerInput = ref<HTMLTextAreaElement | null>(null)

// The queue is FIFO — the user works one item at a time.
const current = computed(() => props.queue[0]!)

// Moving to the next card must not carry the previous card's draft answer
// with it.
watch(() => current.value?.id, async (id) => {
  answer.value = ''
  if (current.value?.kind === 'question' && id) {
    await nextTick()
    answerInput.value?.focus()
  }
})

// Sibling takes on the same brief (drafts=2/3) queue as separate cards, so
// the card names its place among them rather than looking like the only one.
const siblings = computed(() => {
  const group = current.value?.task.variant_group
  if (!group) return []
  return props.queue.filter(c => c.task.variant_group === group)
})
const siblingCount = computed(() => siblings.value.length)
const siblingIndex = computed(
  () => siblings.value.findIndex(c => c.id === current.value?.id) + 1
)

/** The job this subagent was given, named as the main thread's card names it
 *  — the same subagent, so the same words. Falls back to the workspace title
 *  for a task dispatched before goals were carried on the queue. */
const jobName = computed(
  () => current.value?.task.goal || current.value?.task.title || 'Thread'
)

const kindLabel = computed(() =>
  current.value?.kind === 'question' ? 'Needs your answer' : 'Pick one of your options'
)

function sendAnswer() {
  const text = answer.value.trim()
  if (!text) return
  answer.value = ''
  emit('answer', current.value, text)
}
</script>

<style scoped>
/* A check-in lands rather than blinks — the card is keyed on the check-in id,
   so each new one plays this as it takes the front of the queue. It rises
   slightly out of the pile it was waiting in, which is where the next one
   genuinely comes from. (Keyframes: scoped names can't be reached from a
   utility.) */
.check-in {
  animation: check-in-arrive var(--iw-dur-4) var(--iw-ease-spring) both;
}

@keyframes check-in-arrive {
  from { opacity: 0; transform: translateY(6px) scale(0.97); }
  to { opacity: 1; transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .check-in { animation: none; }
}
</style>
