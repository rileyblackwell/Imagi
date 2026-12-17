<template>
  <div class="h-full flex flex-col relative z-10 transition-colors duration-300">
    <!-- Messages Container -->
    <div ref="messagesContainer" class="iw-scroll iw-surface flex-grow overflow-y-auto overflow-x-hidden px-4 py-6">
      <!-- Empty state: one quiet line, nothing to dismiss or click -->
      <div v-if="!processedMessages.length" class="h-full flex items-center justify-center px-6 py-4 text-center min-h-0">
        <p class="text-[13px] text-sl-muted max-w-[240px] leading-relaxed">
          Describe a change and the agent will build it into your app.
        </p>
      </div>
      
      <template v-if="processedMessages.length> 0">
        <!-- The transcript, in the Frame look: the agent speaks under its
             avatar and name, the way the home page's "ask" panel does, and
             the user's messages are quiet bubbles on the right. (The rail-*
             class names are kept as hooks: each entry still has its node,
             which is now the speaker's avatar.) -->
        <div ref="messagesContent" class="relative mx-auto max-w-3xl">
          <template v-for="(message, index) in processedMessages" :key="`msg-${message.id || index}`">
            <!-- When a sitting started: before the first message, and again
                 whenever the user comes back after a break. Centred between
                 two hairlines, on the canvas over the rail, so the rail breaks
                 where the user stepped away; a new sitting gets more room than
                 a new turn. The time is in `faint`, the token kept for
                 timestamps. -->
            <div
              v-if="sessionStarts.has(index)"
              class="session-break relative z-[1] flex items-center gap-3 py-1.5 [.msg-row+&]:mt-7
                before:h-px before:flex-1 before:bg-sl-line before:content-[''] after:h-px after:flex-1 after:bg-sl-line after:content-['']"
              role="separator"
            >
              <span class="shrink-0 text-[12px] font-medium tabular-nums text-sl-faint">
                <time :datetime="sessionIso(message.timestamp)">{{ formatSessionStart(message.timestamp) }}</time>
              </span>
            </div>

            <!-- A thread opens on the coordinator's hand-off, not on something
                 the user typed, so it hangs on the rail as the brief rather
                 than sitting in a user bubble. -->
            <div v-if="isBrief(message, index)"
              :class="['msg-row rail-entry brief-row', ROW, { 'animate-message-in': message.isNew }]">
              <span :class="['rail-node rail-node--brief', NODE.brief]" aria-hidden="true">i</span>
              <p :class="WHO"><span :class="['rail-name', NAME_QUIET]">From the coordinator</span></p>
              <p :class="['brief-text whitespace-pre-wrap break-words', BRIEF_TEXT]">{{ message.content }}</p>
            </div>

            <!-- Errors the running app reported, which the server handed to
                 the coordinator: on the rail as the app speaking, with a red
                 node, not in a bubble as if the user had typed them. -->
            <div v-else-if="message.role === 'user' && message.appError"
              data-testid="app-error-message"
              :class="bubbles
                ? ['msg-row app-note flex flex-col items-center text-center', ROW, { 'animate-fade-in': message.isNew }]
                : ['msg-row rail-entry brief-row', ROW, { 'animate-message-in': message.isNew }]">
              <template v-if="bubbles">
                <!-- Chat: the app is not a person in the conversation, so
                     what it reported sits centred between the bubbles, as a
                     messages app shows a note from the phone itself. -->
                <p class="text-[12px] font-medium text-sl-bad">Your app reported an error</p>
                <p class="app-note-text mt-1 max-w-[85%] whitespace-pre-wrap break-words text-[12px] leading-[1.5] text-sl-muted">{{ appErrorText(message.content) }}</p>
              </template>
              <template v-else>
                <span :class="['rail-node rail-node--error', NODE.error]" aria-hidden="true"><i class="fas fa-exclamation"></i></span>
                <p :class="WHO"><span :class="['rail-name', NAME_QUIET]">Your app reported an error</span></p>
                <p :class="['brief-text whitespace-pre-wrap break-words', BRIEF_TEXT]">{{ appErrorText(message.content) }}</p>
              </template>
            </div>

            <!-- User Message: a single compact bubble that opens the turn, with
                 extra breathing room above it. -->
            <div v-else-if="message.role === 'user'"
              class="msg-row group flex flex-col items-end [.session-break+&]:mt-3"
              :class="[bubbles ? '[.msg-row+&]:mt-4' : '[.msg-row+&]:mt-6', { 'animate-message-in': message.isNew }]"
              :style="message.isNew ? { 'animation-delay': `${message.enterDelay}ms` } : {}">
              <!-- The one element that gets a bubble. Desk: the user's own
                   words wear Frame's lilac-to-sky wash (MessageBubble.vue),
                   so what you said stands apart from everything the
                   coordinator and its threads report. Long unbroken strings
                   (paths, URLs) wrap instead of widening the chat. -->
              <MessageBubble from="me" class="user-bubble">
                <p class="whitespace-pre-wrap break-words text-[14px] leading-[1.5]">{{ message.content }}</p>
              </MessageBubble>
              <!-- Checkpoint: rewind files + conversation to just before this
                   message. Revealed on hover/focus so the transcript stays
                   quiet. Restore chips belong to canonical-tree threads
                   (chat/lead) and hide while a canonical run is live — the
                   parent gates both via can-restore; task transcripts never
                   show them. -->
              <button
                v-if="message.checkpoint && message.dbId && restoreAllowed"
                type="button"
                class="mt-1 inline-flex items-center rounded-full px-2 py-0.5 text-[12px] font-medium text-sl-faint hover:text-sl-text hover:bg-sl-chip-bg opacity-0 group-hover:opacity-100 focus-visible:opacity-100
                  [transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),background-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out)]
                  focus-visible:shadow-iw-focus focus-visible:![outline:none] [@media(hover:none)]:!opacity-[0.55]"
                title="Restore your app and this conversation to the moment before this message"
                @click="emit('restore-checkpoint', message)"
              >
                Restore checkpoint
              </button>
            </div>

            <!-- Assistant Message. In the chat look (bubbles), the agent's
                 words are a grey bubble on the left, with no avatar or name:
                 the side says who is talking, as in a phone's messages app.
                 Anything it started (a thread's card) hangs under the bubble
                 at full width.

                 On the rail (a thread's chat, for now): the agent's avatar
                 and name, then its words on the floor — no box. A question
                 still waiting on the user is the home page's "ask" panel: a
                 card with the orange "Needs your answer" chip, the question a
                 step larger, and the answers as pills, so it is the one thing
                 in the log that asks to be read. -->
            <div v-else-if="message.role === 'assistant'"
              class="msg-row assistant-response min-w-0 text-[14px] leading-[1.6] [overflow-wrap:anywhere] [.session-break+&]:mt-3"
              :class="[
                { 'animate-message-in': message.isNew },
                bubbles
                  ? ['flex flex-col items-start [.msg-row+&]:mt-4', { 'message-asking': message.question && isAnswerable(index) }]
                  : ['rail-entry [.msg-row+&]:mt-5', message.question && isAnswerable(index)
                    ? 'rail-entry--asking iw-card relative p-4'
                    : 'relative'],
              ]"
              :style="message.isNew ? { 'animation-delay': `${message.enterDelay}ms` } : {}">
              <!-- A question still waiting on the user, in the chat look: the
                   orange chip over the bubble, the one orange thing there. -->
              <p
                v-if="bubbles && message.question && isAnswerable(index)"
                class="mb-1.5 flex"
              ><span class="rail-tag iw-ask">Needs your answer</span></p>
              <!-- Who is speaking: the coordinator's avatar, or a thread's
                   quieter hairline mark. In the asking card it sits in the
                   card's padding. -->
              <span v-if="!bubbles && message.question && isAnswerable(index)" :class="['rail-node rail-node--wait', NODE_ASK[agentKind]]" aria-hidden="true">{{ agentKind === 'coordinator' ? 'i' : '' }}</span>
              <span v-else-if="!bubbles" :class="['rail-node', `rail-node--${agentKind}`, NODE[agentKind]]" aria-hidden="true">{{ agentKind === 'coordinator' ? 'i' : '' }}</span>
              <p v-if="!bubbles" :class="WHO">
                <span :class="['rail-name', NAME]">{{ speakerName }}</span>
                <!-- The ask panel's chip: the one orange thing in the log. -->
                <span
                  v-if="message.question && isAnswerable(index)"
                  class="rail-tag iw-ask ml-auto"
                >Needs your answer</span>
              </p>
              <!-- Hand-offs and questions are left out: each already has
                   its own card in the chat. -->
              <AgentActivityFeed
                v-if="activityVisible && message.activity?.length"
                :steps="message.activity"
                :omit="HANDOFF_TOOLS"
                :streaming="isStreamingMessage(index)"
                class="mb-2.5"
              />
              <AgentPlanChecklist
                v-if="message.plan?.length"
                :steps="message.plan"
                class="mb-2.5"
              />
              <!-- The reply in the text colour, with faint list markers
                   instead of the typography plugin's gray. A question waiting
                   on the user reads a step larger (15px), as the ask panel's
                   does. Markdown inside is styled in <style> (it arrives via
                   v-html). -->
              <!-- In the chat look the reply sits in the agent's bubble; on the
                   rail the wrapper is display: contents and changes nothing. -->
              <component
                :is="bubbles ? MessageBubble : 'div'"
                v-if="message.content && message.content.trim().length> 0"
                :class="bubbles ? 'agent-bubble' : 'contents'"
              >
              <div
                class="prose prose-gray dark:prose-invert max-w-none prose-p:my-2 prose-headings:mb-3 prose-headings:mt-4 prose-headings:font-semibold leading-[1.6] text-sl-text
                  [--tw-prose-body:var(--sl-text)] [--tw-prose-invert-body:var(--sl-text)] [--tw-prose-bold:var(--sl-text)]
                  [--tw-prose-invert-bold:var(--sl-text)] [--tw-prose-headings:var(--sl-text)] [--tw-prose-invert-headings:var(--sl-text)]
                  [--tw-prose-links:var(--sl-text)] [--tw-prose-invert-links:var(--sl-text)]
                  marker:text-sl-faint"
                :class="[
                  message.question && isAnswerable(index) ? 'text-[15px] prose-p:my-1.5' : 'text-[14px]',
                  // In a bubble the bubble's own padding is the margin.
                  bubbles && '[&>:first-child]:mt-0 [&>:last-child]:mb-0',
                ]"
                v-html="formatMessage(message, index)"
              />
              </component>
              <!-- A question with one-tap answers or a sketch. Only the newest
                   one can still be answered; older ones show what was picked. -->
              <QuestionChoices
                v-if="message.question"
                :options="message.question.options || []"
                :visual="message.question.visual || ''"
                :disabled="!isAnswerable(index)"
                :picked="pickedAnswer(index)"
                @pick="emit('answer', $event)"
              />
              <!-- Subagents this reply kicked off, one card each. A card is
                   the whole of what the main thread says about a subagent,
                   from kickoff to sign-off: it names the job, reports where
                   the work stands, and opens that subagent's thread. When one
                   finishes it says so here, in place — nothing arrives
                   underneath as a second telling. -->
              <div v-if="message.dispatchedTasks?.length" class="dispatch-list mt-3 flex w-full flex-col gap-3">
                <DispatchCard
                  v-for="task in message.dispatchedTasks"
                  :key="task.conversationId"
                  :title="task.title"
                  :instance="dispatchInstance(task.conversationId)"
                  @open="emit('open-task', task.conversationId)"
                  @retry="agentStore.retryTask(task.conversationId)"
                  @dismiss="discardThread(task.conversationId)"
                />
              </div>
              <!-- The hand-back. A subagent working is only half the news; the
                   other half is that the user is not waiting on it. Said by
                   the workspace rather than by the lead, because it is the
                   same sentence every time and it is a fact about how this
                   place works, not about this job.

                   It appears under the newest hand-off with work still in
                   flight, and goes when that work lands — so it is never a
                   stale invitation sitting under a finished card, and never
                   repeats down a thread full of them. -->
              <!-- Deliberately the quietest thing in the turn: caption-sized
                   muted text rather than the 14px ink the reply is set in. It
                   fades as it leaves, rather than blinking out from under the
                   card that just turned green. -->
              <Transition
                enter-active-class="[transition:opacity_var(--iw-dur-3)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-out)] motion-reduce:[transition:none]"
                enter-from-class="-translate-y-0.5 opacity-0"
                leave-active-class="[transition:opacity_var(--iw-dur-3)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-out)] motion-reduce:[transition:none]"
                leave-to-class="-translate-y-0.5 opacity-0"
              >
                <p v-if="index === handbackIndex" class="handback mt-2 text-[12px] leading-[1.5] text-sl-faint">
                  Running in the background — go ahead and send your next message.
                </p>
              </Transition>
              <!-- Which parts of the app this reply changed, by plain name,
                   with each change's code folded away behind "Show code". -->
              <ChangedFiles
                v-if="message.fileChanges?.length || message.filesChanged?.length"
                :changes="message.fileChanges"
                :paths="message.filesChanged"
              />
            </div>

            <!-- System Message: nobody speaking. In the chat look a small
                 centred line between the bubbles; on the rail a small quiet
                 node. -->
            <div v-else-if="bubbles"
              :class="['msg-row system-note text-center', ROW, { 'animate-fade-in': message.isNew }]"
              :style="message.isNew ? { 'animation-delay': `${message.enterDelay}ms` } : {}">
              <p class="mx-auto max-w-[85%] text-[12px] leading-[1.45] text-sl-muted">{{ message.content }}</p>
            </div>
            <div v-else
              :class="['msg-row rail-entry', ROW, { 'animate-fade-in': message.isNew }]"
              :style="message.isNew ? { 'animation-delay': `${message.enterDelay}ms` } : {}">
              <span :class="['rail-node', NODE.note]" aria-hidden="true"></span>
              <p class="flex min-h-[22px] items-center pl-[30px] text-[13px] leading-[1.45] text-sl-muted">{{ message.content }}</p>
            </div>
          </template>

          <!-- Agent activity indicator. Hidden while the reply itself is
               streaming in — the growing message already shows progress.
               It fades both ways: when the reply starts arriving this hands
               over to the text rather than vanishing out from under it. -->
          <Transition
            enter-active-class="[transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-2)_var(--iw-ease-out)]"
            enter-from-class="translate-y-1 opacity-0"
            leave-active-class="[transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-2)_var(--iw-ease-out)]"
            leave-to-class="translate-y-1 opacity-0"
          >
            <!-- In the chat look, what the agent is doing is the "typing"
                 bubble on its side: the working dot and the plain-words
                 reading, in the agent's grey. -->
            <div v-if="showActivityIndicator && bubbles" :class="['msg-row flex flex-col items-start', ROW]">
              <MessageBubble class="agent-status agent-typing flex items-center gap-2.5 !py-2">
                <span class="iw-live !h-1.5 !w-1.5 shrink-0" aria-hidden="true"></span>
                <Transition
                  mode="out-in"
                  type="transition"
                  enter-active-class="[transition:opacity_var(--iw-dur-1)_var(--iw-ease-out),transform_var(--iw-dur-1)_var(--iw-ease-out)]"
                  enter-from-class="translate-y-[3px] opacity-0"
                  leave-active-class="[transition:opacity_var(--iw-dur-1)_var(--iw-ease-out),transform_var(--iw-dur-1)_var(--iw-ease-out)]"
                  leave-to-class="-translate-y-[3px] opacity-0"
                >
                  <span :key="statusLabel" class="text-[13px] font-medium text-sl-muted">{{ statusLabel }}</span>
                </Transition>
              </MessageBubble>
            </div>
            <div v-else-if="showActivityIndicator" :class="['msg-row rail-entry', ROW]">
              <!-- The live node: the workspace's working dot, whose disc, ring
                   and grid come from .iw-live-node (styles/workspace.css). -->
              <span :class="['rail-node iw-live-node', NODE.live]" aria-hidden="true"><span class="iw-live"></span></span>
              <div class="agent-status flex min-h-[22px] items-center gap-2.5 pl-[30px]">
                <!-- Keyed on the reading so each new step cross-fades in
                     place, the same way the pane masthead's status does. -->
                <Transition
                  mode="out-in"
                  type="transition"
                  enter-active-class="[transition:opacity_var(--iw-dur-1)_var(--iw-ease-out),transform_var(--iw-dur-1)_var(--iw-ease-out)]"
                  enter-from-class="translate-y-[3px] opacity-0"
                  leave-active-class="[transition:opacity_var(--iw-dur-1)_var(--iw-ease-out),transform_var(--iw-dur-1)_var(--iw-ease-out)]"
                  leave-to-class="-translate-y-[3px] opacity-0"
                >
                  <span :key="statusLabel" class="iw-live-text text-[13px] font-medium">{{ statusLabel }}</span>
                </Transition>
              </div>
            </div>
          </Transition>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { marked } from 'marked'
import DOMPurify from 'isomorphic-dompurify'
import { ref, nextTick, watch, onMounted, onBeforeUnmount, onActivated, onDeactivated, computed } from 'vue'
import type { AgentInstance, AIMessage } from '@/apps/imagi/build/types/services'
import AgentActivityFeed from '@/apps/imagi/build/components/molecules/chat/AgentActivityFeed.vue'
import ChangedFiles from '@/apps/imagi/build/components/molecules/chat/ChangedFiles.vue'
import { HANDOFF_TOOLS } from '@/apps/imagi/build/utils/activitySteps'
import AgentPlanChecklist from '@/apps/imagi/build/components/molecules/chat/AgentPlanChecklist.vue'
import DispatchCard from '@/apps/imagi/build/components/molecules/chat/DispatchCard.vue'
import QuestionChoices from '@/apps/imagi/build/components/molecules/chat/QuestionChoices.vue'
import MessageBubble from '@/apps/imagi/build/components/molecules/chat/MessageBubble.vue'
import { useAgentStore } from '@/apps/imagi/build/stores/agentStore'
import { sessionStartIndexes, formatSessionStart, sessionIso } from '@/apps/imagi/build/utils/sessionBreaks'

marked.setOptions({
  gfm: true,
  breaks: true,
})

// Extended AIMessage interface to include isNew flag
interface ProcessedMessage extends AIMessage {
  isNew?: boolean;
  isTyping?: boolean;
  /** Milliseconds this message waits before playing its entrance */
  enterDelay?: number;
}

/* Both show* flags are declared through withDefaults on purpose. Vue casts an
   absent Boolean prop to false, so a type-only optional `showActivity?: boolean`
   defaulted OFF — the opposite of what its own comment promised, which is why
   subagent transcripts were quietly dropping their activity feed. Naming the
   default here is what makes "omit it and you get it" true. */
const props = withDefaults(defineProps<{
  messages: AIMessage[]
  isProcessing?: boolean
  /** What the agent is doing right now; empty while its reply is streaming. */
  statusText?: string
  /** Whether restore chips may show: false on task transcripts (their edits
   *  live in a worktree, not the canonical timeline) and while a
   *  canonical-tree run is live. Omitted = fall back to !isProcessing. */
  canRestore?: boolean
  /** Whether to show the per-reply tool-activity feed. Off on the main thread,
   *  where the lead's only tool call is the hand-off itself and the dispatch
   *  card below already reports it. Defaults on, so a thread's transcript
   *  shows its work as a few plain, grouped steps (hand-offs and questions
   *  left out, since their cards report them). */
  showActivity?: boolean
  /** Whose transcript this is. A thread's nodes are blue rings and its first
   *  message is the coordinator's brief; the coordinator wears the lit mark. */
  agentKind?: 'coordinator' | 'thread'
  /** The name over the agent's replies: "Coordinator", or the thread's job. */
  agentName?: string
}>(), { showActivity: true, agentKind: 'coordinator', agentName: '' })

/* ── The transcript ───────────────────────────────────────────────────────
   Every agent entry opens on its speaker: a 22px avatar (the node) at the
   left of a name row, the words flush under it, as in the home page's "ask"
   panel. Messages within a turn sit 1.25rem apart, and the first message of
   a sitting sits just under its time. */
const ROW = 'relative [.msg-row+&]:mt-5 [.session-break+&]:mt-3'

/** The avatar, at the start of the name row. */
const NODE_AT = 'absolute left-0 top-0 grid h-[22px] w-[22px] place-items-center rounded-[50%]'
const NODE: Record<string, string> = {
  // The coordinator: the ask panel's avatar, the orange disc with its "i".
  coordinator: `${NODE_AT} iw-avatar`,
  // A thread: a quieter hairline disc.
  thread: `${NODE_AT} iw-avatar iw-avatar--thread`,
  // The app reporting an error: a red-tinted disc.
  error: `${NODE_AT} bg-[color:color-mix(in_srgb,var(--sl-bad)_12%,transparent)] text-[0.5625rem] text-sl-bad`,
  // The coordinator's brief, opening a thread: the coordinator's avatar.
  brief: `${NODE_AT} iw-avatar`,
  // A system note: a small quiet dot, centred in the avatar's column.
  note: 'absolute left-[7.5px] top-[7.5px] h-[7px] w-[7px] rounded-[50%] bg-sl-faint opacity-70',
  // Placement over .iw-live-node, which would make it relative and round.
  live: '!absolute left-0 top-0',
}

/** The avatar in the asking card, set in the card's 16px padding. */
const NODE_ASK: Record<string, string> = {
  coordinator: 'absolute left-4 top-4 iw-avatar',
  thread: 'absolute left-4 top-4 iw-avatar iw-avatar--thread',
}

/** The speaker's row: room for the avatar, then the name. */
const WHO = 'iw-who mb-1.5 pl-[30px]'
const NAME = 'font-semibold text-sl-text [overflow-wrap:anywhere]'
/** The coordinator's brief and the app's errors are quoted, not spoken. */
const NAME_QUIET = 'font-medium text-sl-muted [overflow-wrap:anywhere]'
/** The brief a thread opens on: the coordinator's words, in an inset field. */
const BRIEF_TEXT = 'rounded-[10px] bg-[color:var(--fm-panel-tint)] px-3 py-2.5 text-[13px] leading-[1.55] text-sl-muted'

/**
 * The chat look: messages as bubbles, the person's on the right in ink and
 * the agent's on the left in grey, with no avatar or name, and only threads'
 * cards between them. The coordinator wears it; a thread's chat keeps the
 * rail until it moves over too (the bubble is shared, MessageBubble.vue).
 */
const bubbles = computed(() => props.agentKind === 'coordinator')

const speakerName = computed(() =>
  props.agentName || (props.agentKind === 'thread' ? 'Thread' : 'Coordinator')
)

/** A thread's transcript opens on the brief the coordinator handed it. */
function isBrief(message: AIMessage, index: number): boolean {
  return props.agentKind === 'thread' && index === 0 && message.role === 'user'
}

const activityVisible = computed(() => props.showActivity)

const restoreAllowed = computed(() =>
  props.canRestore !== undefined ? props.canRestore : !props.isProcessing
)

/**
 * Show the activity indicator while the agent works, except when the reply is
 * actively streaming (last message is the assistant's, growing in place) and
 * nothing else is going on — then the indicator would just dangle beneath it.
 * A tool call mid-run sets statusText again, which brings the indicator back.
 */
const showActivityIndicator = computed(() => {
  if (!props.isProcessing) return false
  if (props.statusText) return true
  const last = props.messages[props.messages.length - 1]
  return !(last?.role === 'assistant' && (last.content || '').trim().length > 0)
})

/** The indicator's current reading, with the generic fallback applied once so
 *  the cross-fade keys off the text actually on screen. */
const statusLabel = computed(() => props.statusText || 'Working…')

const emit = defineEmits<{
  (e: 'restore-checkpoint', message: AIMessage): void
  /** A dispatch card was clicked — open that subagent's thread */
  (e: 'open-task', conversationId: number): void
  /** One of a question's one-tap answers was picked */
  (e: 'answer', option: string): void
}>()

/** A question can be answered while it is the last word in the transcript
 *  and nothing is running. */
function isAnswerable(index: number): boolean {
  return !props.isProcessing && index === processedMessages.value.length - 1
}

/** The answer the user gave to the question at `index`, when it was one of
 *  its choices — so an answered question shows what was picked. */
function pickedAnswer(index: number): string {
  const options = processedMessages.value[index]?.question?.options || []
  const reply = processedMessages.value.slice(index + 1).find(m => m.role === 'user')
  const text = (reply?.content || '').trim()
  return options.includes(text) ? text : ''
}

// Dispatch cards show the subagent's live state, so the store is read
// directly — the card in an old reply keeps telling the truth as the task
// progresses (working → complete, with its summary), without threading props
// through.
const agentStore = useAgentStore()

/** The live subagent behind a dispatch card, or null before the store has it
 *  (a card rendered straight from a reloaded transcript, or a dispatch whose
 *  instance has not been adopted yet) — the card falls back to "Starting…". */
function dispatchInstance(conversationId: number): AgentInstance | null {
  return agentStore.instances.find(i => i.conversationId === conversationId) ?? null
}

/** A stopped thread the user is done with: dismissing it frees the
 *  worktree its run was holding. Nothing it did reached the app. */
async function discardThread(conversationId: number) {
  const instance = dispatchInstance(conversationId)
  if (!instance) return
  try {
    await agentStore.dismissTaskInstance(instance.id)
  } catch (e) {
    console.error('Failed to discard thread', e)
  }
}

/**
 * Whether this subagent is still on its way — the two states where its card
 * reads "starting" or "working". A missing instance counts as live for the
 * same reason the card falls back to "starting": it has been dispatched and
 * nothing has come back.
 *
 * A subagent stopped on a question is deliberately NOT live here: it is
 * waiting on the user, and telling them to go do something else is the wrong
 * thing to say next to a card asking them to answer.
 */
function taskIsLive(conversationId: number): boolean {
  const instance = dispatchInstance(conversationId)
  if (!instance) return true
  return instance.isProcessing || instance.reviewStatus === 'active'
}

/**
 * The reply the hand-back note belongs under, or -1 for none.
 *
 * Strictly the NEWEST hand-off, and only while its work is still in flight.
 * The note is the beat right after handing something over — "that's away, you
 * are not waiting on it" — so it belongs at the bottom of the thread, where
 * the user just typed. Searching further back for any live subagent would pin
 * it mid-scroll under an older card (a run stranded by a reload stays "live"
 * forever), which reads as a stray line rather than an answer to what the
 * user just did.
 */
const handbackIndex = computed(() => {
  const messages = processedMessages.value
  for (let i = messages.length - 1; i >= 0; i--) {
    const tasks = messages[i]?.dispatchedTasks
    if (!tasks?.length) continue
    return tasks.some(task => taskIsLive(task.conversationId)) ? i : -1
  }
  return -1
})

// Refs and reactive state
const messagesContainer = ref<HTMLElement | null>(null)
const previousMessageCount = ref(0)

/** How far apart consecutive arrivals are spaced, and how many get spaced. */
const ENTER_STAGGER_MS = 60
const ENTER_STAGGER_MAX = 4

// Process messages to add isNew flag for animations
const processedMessages = computed<ProcessedMessage[]>(() => {
  const firstNew = previousMessageCount.value
  return props.messages.map((message, index) => {
    // Only mark messages as new if they're newly added
    const isNew = index >= firstNew;

    // The stagger counts from the first *new* message, not from the top of
    // the conversation. Keyed off the absolute index it grew with the
    // transcript — message 40 of a long thread waited two seconds to fade in,
    // which read as the reply having stalled. Capped as well, so a batch
    // arriving at once still resolves promptly.
    const enterDelay = isNew
      ? Math.min(index - firstNew, ENTER_STAGGER_MAX) * ENTER_STAGGER_MS
      : 0;

    return {
      ...message,
      isNew,
      enterDelay
    };
  });
});

/** Where each sitting starts: the first message, and any message that comes
 *  after a long enough quiet spell (see utils/sessionBreaks). */
const sessionStarts = computed(() => sessionStartIndexes(props.messages))

/** What the app reported, without the framing written for the coordinator:
 *  the fenced error lines. */
function appErrorText(content: string): string {
  const fenced = content.match(/"""\n([\s\S]*?)\n"""/g)
  if (!fenced) return content
  return fenced.map(block => block.slice(4, -4)).join('\n')
}

/** The reply currently streaming in is the last message while a run is active. */
function isStreamingMessage(index: number): boolean {
  return !!props.isProcessing && index === props.messages.length - 1
}

// --- Autoscroll ---------------------------------------------------------
// Only follow the conversation while the user is pinned near the bottom;
// scrolling up to read pauses following until they return.
const PIN_THRESHOLD_PX = 80
const isPinnedToBottom = ref(true)

/** The transcript itself, inside the scroll box. Its height is what grows
 *  when a card, a font or a code block finishes laying out after the jump to
 *  the bottom; the box's own size does not change then. */
const messagesContent = ref<HTMLElement | null>(null)

/** A smooth scroll of our own is under way. Its scroll events start far from
 *  the bottom, so read naively they would unpin the transcript before it got
 *  there, and anything that grew meanwhile would never be followed. */
let autoScrolling = false
/** A finger is on the transcript (phones). Following then would yank the
 *  page out from under the drag, which is what made it feel jumpy. */
let touching = false

function distanceFromBottom(el: HTMLElement): number {
  return el.scrollHeight - el.scrollTop - el.clientHeight
}

function handleScroll() {
  const el = messagesContainer.value
  if (!el) return
  const atBottom = distanceFromBottom(el) <= PIN_THRESHOLD_PX
  if (atBottom) {
    isPinnedToBottom.value = true
    // Close enough that what is left of our own glide no longer matters.
    if (distanceFromBottom(el) <= 1) autoScrolling = false
    return
  }
  // Mid-glide, the distance says nothing about where the user wants to be.
  if (autoScrolling) return
  isPinnedToBottom.value = false
}

/** The user took hold of the transcript: whatever glide we started is theirs
 *  to interrupt, and from here their scrolling decides what is pinned. */
const USER_SCROLL_EVENTS = ['wheel', 'keydown', 'pointerdown'] as const
function onUserScrollIntent() {
  autoScrolling = false
}

function onTouchStart() {
  touching = true
  autoScrolling = false
}

function onTouchEnd() {
  touching = false
  // Momentum may still be carrying the list; the scroll events it fires
  // settle the pin. If they left it at the bottom, catch up on anything that
  // arrived while the finger was down.
  if (isPinnedToBottom.value) scheduleScrollToBottom('auto')
}

// rAF-throttled: at most one scroll per frame, measured after Vue has
// patched the DOM (render flush happens in a microtask, before the frame).
// An instant jump asked for in the same frame as a glide wins: it is the
// request that has to land exactly.
// `frameQueued`, not the frame id, says whether one is waiting: a frame that
// runs at once (a test's stub) would otherwise leave its id behind and block
// every later scroll.
let scrollFrame: number | null = null
let frameQueued = false
let pendingBehavior: ScrollBehavior = 'auto'
function scheduleScrollToBottom(behavior: ScrollBehavior) {
  if (frameQueued) {
    if (behavior === 'auto') pendingBehavior = 'auto'
    return
  }
  frameQueued = true
  pendingBehavior = behavior
  scrollFrame = requestAnimationFrame(() => {
    frameQueued = false
    scrollFrame = null
    const behavior = pendingBehavior
    const el = messagesContainer.value
    if (!el || touching) return
    autoScrolling = behavior === 'smooth'
    if (typeof el.scrollTo === 'function') {
      el.scrollTo({ top: el.scrollHeight, behavior })
    } else {
      // jsdom (tests) has no Element#scrollTo
      el.scrollTop = el.scrollHeight
    }
  })
}

function followConversation(behavior?: ScrollBehavior) {
  if (isPinnedToBottom.value) {
    // Instant jumps while streaming; smooth for one-off additions
    scheduleScrollToBottom(behavior ?? (props.isProcessing ? 'auto' : 'smooth'))
  }
}

// New messages: track the count for entry animations, then follow
watch(() => props.messages.length, (newLength, oldLength) => {
  // Only update the animation state after rendering is complete
  nextTick(() => {
    previousMessageCount.value = newLength
    // A transcript arriving all at once (opening the workspace, the history
    // loading in) jumps straight to its end: a long smooth glide is slow on a
    // phone and lands short if anything grows on the way.
    followConversation(!oldLength ? 'auto' : undefined)
  })
}, { immediate: true })

// Streaming deltas: watch the last message's size instead of deep-watching
// (and re-serializing) the whole conversation on every SSE event. Activity
// steps count too so the feed growing keeps the view pinned.
// A new message changes this too; the count watcher above owns that case.
watch(() => {
  const last = props.messages[props.messages.length - 1]
  return `${props.messages.length}:${last?.content?.length ?? 0}:${last?.activity?.length ?? 0}`
}, (now, before) => {
  if (now.split(':')[0] !== before?.split(':')[0]) return
  followConversation()
})

// Two things change size without a scroll event. The viewport shrinks when
// something docks under it (the threads queue appearing above the composer, a
// taller draft), and the transcript grows after it is drawn (a thread card or
// a font settling in, a code block laying out). Either way, without this the
// newest message (often a question waiting on the user) ends up hidden under
// the composer.
let viewportObserver: ResizeObserver | null = null

watch(messagesContent, (el, old) => {
  if (old) viewportObserver?.unobserve(old)
  if (el) viewportObserver?.observe(el)
})

// Initial scroll when component is mounted
onMounted(() => {
  const el = messagesContainer.value
  if (el) {
    el.addEventListener('scroll', handleScroll, { passive: true })
    // Wheel, keys and the scrollbar: any of them means the user is steering.
    for (const type of USER_SCROLL_EVENTS) el.addEventListener(type, onUserScrollIntent, { passive: true })
    el.addEventListener('touchstart', onTouchStart, { passive: true })
    el.addEventListener('touchend', onTouchEnd, { passive: true })
    el.addEventListener('touchcancel', onTouchEnd, { passive: true })
  }
  if (typeof ResizeObserver !== 'undefined' && el) {
    viewportObserver = new ResizeObserver(() => {
      if (isPinnedToBottom.value) scheduleScrollToBottom('auto')
    })
    viewportObserver.observe(el)
    if (messagesContent.value) viewportObserver.observe(messagesContent.value)
  }
  nextTick(() => {
    // Initialize previous message count
    previousMessageCount.value = props.messages.length
    scheduleScrollToBottom('auto')
  })
})

// The workspace keeps this pane alive while a phone shows Threads or the
// preview, and a box taken out of the page loses its scroll position. Coming
// back, land where the user left off: the newest message if they were
// following, their place in the history if they had scrolled up to read.
let savedScrollTop: number | null = null
onDeactivated(() => {
  savedScrollTop = messagesContainer.value?.scrollTop ?? null
  touching = false
  autoScrolling = false
})
onActivated(() => {
  if (isPinnedToBottom.value) {
    scheduleScrollToBottom('auto')
  } else if (savedScrollTop !== null && messagesContainer.value) {
    messagesContainer.value.scrollTop = savedScrollTop
  }
})

onBeforeUnmount(() => {
  const el = messagesContainer.value
  el?.removeEventListener('scroll', handleScroll)
  for (const type of USER_SCROLL_EVENTS) el?.removeEventListener(type, onUserScrollIntent)
  el?.removeEventListener('touchstart', onTouchStart)
  el?.removeEventListener('touchend', onTouchEnd)
  el?.removeEventListener('touchcancel', onTouchEnd)
  viewportObserver?.disconnect()
  viewportObserver = null
  if (frameQueued && scrollFrame !== null) cancelAnimationFrame(scrollFrame)
  frameQueued = false
  scrollFrame = null
})

// Rendered-HTML cache: markdown parsing + sanitization run once per
// (message, size), so a streaming delta only re-renders the growing message
// instead of the whole conversation. Never evicted — conversations are
// bounded, and stale keys are just unused strings. The source content is
// stored alongside the HTML and verified on hit: end-of-run reconciliation
// rewrites a message wholesale, and the corrected text can collide with a
// previously rendered prefix of the same length.
const renderedHtmlCache = new Map<string, { content: string; html: string }>()

const formatMessage = (message: AIMessage, index: number): string => {
  const content = message.content || ''
  if (!content) {
    return ''
  }

  // Same identity fallback as the template's v-for key
  const cacheKey = `${message.id || index}:${content.length}`
  const cached = renderedHtmlCache.get(cacheKey)
  if (cached !== undefined && cached.content === content) {
    return cached.html
  }

  let html: string
  try {
    // Parse markdown (fenced code included) and sanitize to prevent XSS
    html = DOMPurify.sanitize(marked.parse(content).toString())
  } catch (e) {
    console.error('Error parsing markdown:', e)
    html = DOMPurify.sanitize(content)
  }
  renderedHtmlCache.set(cacheKey, { content, html })
  return html
}
</script>

<style scoped>
/* Markdown arrives via v-html and never gets the scope attribute, so styling
   it needs :deep. Fenced code sits in an inset field (the panel tint, a
   hairline, 10px corners) and scrolls within its own box; inline code is a
   quiet grey chip in the text colour. */
.prose :deep(pre) {
  background: var(--fm-panel-tint);
  border: 1px solid var(--sl-line);
  border-radius: 10px;
  padding: 0.75rem 0.875rem;
  margin: 0.75rem 0;
  overflow-x: auto;
  font-size: 0.75rem;
  line-height: 1.6;
  color: var(--sl-text);
}

.prose :deep(code) {
  color: var(--sl-text);
  background: var(--sl-chip-bg);
  padding: 0.125rem 0.375rem;
  border-radius: 0.375rem;
  font-size: 0.85em;
  font-weight: 500;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

/* The typography plugin wraps inline code in backticks — the chip already
   says "code" */
.prose :deep(code::before),
.prose :deep(code::after) {
  content: none;
}

/* Inside a fenced block the inline-code pill styling resets away */
.prose :deep(pre code) {
  display: block;
  background: transparent;
  border: none;
  padding: 0;
  color: inherit;
  font-size: inherit;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace;
}

/* Wide tables scroll within their own box; the container clips overflow, so
   without this their far columns would be cut off with no way to reach them. */
.prose :deep(table) {
  display: block;
  max-width: 100%;
  overflow-x: auto;
}

/* Message animations. A message settles up into place with a trace of
   overshoot — closer to something being set down than to a fade. These stay
   CSS: a scoped @keyframes name is hashed, so no utility can reference it. */
@keyframes message-in {
  from {
    opacity: 0;
    transform: translateY(10px) scale(0.99);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

@keyframes fade-in {
  from {
    opacity: 0;
  }
  to {
    opacity: 1;
  }
}

.animate-message-in {
  animation: message-in var(--iw-dur-3) var(--iw-ease-spring) both;
}

.animate-fade-in {
  animation: fade-in var(--iw-dur-3) var(--iw-ease-out) both;
}

@media (prefers-reduced-motion: reduce) {
  .animate-message-in,
  .animate-fade-in {
    animation: none;
  }
}
</style>
