<!--
  AgentManagerPanel.vue — the threads pane.

  Every thread the coordinator has dispatched, laid out as a desk (the Desk
  design): what finished while you were away, a "Needs you" inbox you can
  answer from, the jobs in progress and the finished ones, each as the same
  slim card the coordinator's chat shows (ThreadCard), so a thread looks the
  same wherever it appears. Opening a thread shows its transcript with a composer, so
  the user can steer it directly; its results and questions still report back
  to the coordinator.
-->
<template>
  <div class="iw-surface relative overflow-hidden h-full bg-canvas transition-colors duration-300">
    <!-- Opening a thread is a navigation, so it moves like one: the list
         slides out to the left as the thread comes in from the right, and
         back the other way on the return (push: the deeper view comes
         forward; pop: the same movement, reversed). The leaving pane is taken
         out of flow so the two cross in place rather than one waiting for the
         other to finish — otherwise the incoming view would stack below the
         outgoing one and the pane would grow to twice its height mid-way. -->
    <Transition
      enter-active-class="[transition:opacity_var(--iw-dur-3)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-out)]"
      leave-active-class="absolute inset-0 [transition:opacity_var(--iw-dur-3)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-out)]"
      :enter-from-class="opened || memoryOpen ? 'opacity-0 [transform:translateX(14px)]' : 'opacity-0 [transform:translateX(-14px)]'"
      :leave-to-class="opened || memoryOpen ? 'opacity-0 [transform:translateX(-10px)]' : 'opacity-0 [transform:translateX(10px)]'"
    >
    <!-- Reading (and steering) one thread. It happens here rather than in the
         chat pane on purpose: opening a thread must not displace the
         coordinator chat and its draft. -->
    <div v-if="opened" key="opened" class="w-full flex flex-col h-full">
      <WorkspacePaneHeader
        :title="opened.title || 'Thread'"
        :status="openedStatus"
        :state="openedState"
        :switches="[{ id: 'back', icon: 'fas fa-layer-group', label: 'Threads', direction: 'back' }]"
        @switch="closeOpened"
      />

      <!-- The job this thread is doing: the brief in plain words, and the
           painted bar while it runs. Steps stay in the
           transcript below; this panel is the one line you came to read. -->
      <section class="thread-job mx-3 mt-2.5 mb-1 flex items-start gap-3 p-3 rounded-[16px] border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel)]">
        <div class="flex-1 min-w-0">
          <p class="text-[0.75rem] font-semibold text-sl-faint">The job</p>
          <p class="thread-job__brief mt-0.5 text-[0.8125rem] leading-[1.45] text-sl-text line-clamp-3">{{ openedBrief }}</p>
          <div v-if="opened.isProcessing" class="thread-job__bar mt-2 h-1 rounded-full bg-sl-chip-bg overflow-hidden" role="presentation">
            <i class="block h-full rounded-full bg-[linear-gradient(90deg,#ffb48f,#b9a8ff_50%,#9ed0ff)]"></i>
          </div>
        </div>
      </section>

      <div class="flex-1 min-h-0 overflow-hidden flex flex-col">
        <!-- Keyed by instance: scroll position belongs to one transcript. -->
        <ChatConversation
          :key="opened.id"
          :messages="opened.conversation"
          :is-processing="!!opened.isProcessing"
          :status-text="opened.statusText || ''"
          :can-restore="false"
          agent-kind="thread"
          @open-task="openByConversation"
          @answer="store.steerThread(opened.id, $event)"
          class="flex-1"
        />
      </div>

      <!-- The user can steer a thread from inside it: what they type is its
           next turn, the same as a follow-up the coordinator forwards. -->
      <ThreadComposer :instance="opened" @back="closeOpened" />
    </div>

    <!-- The project's shared memory: what every thread reads. Opened from
         this pane's header, because it is the one thing the threads share. -->
    <div v-else-if="memoryOpen" key="memory" class="w-full flex flex-col h-full">
      <WorkspacePaneHeader
        title="Project memory"
        :status="memoryStatus"
        state="idle"
        :switches="[{ id: 'back', icon: 'fas fa-layer-group', label: 'Threads', direction: 'back' }]"
        @switch="memoryOpen = false"
      />
      <div class="iw-scroll flex-1 min-h-0 overflow-y-auto">
        <ProjectMemoryPanel />
      </div>
    </div>

    <div v-else key="list" class="w-full flex flex-col h-full">
    <!-- Header: the same plate the chat pane wears, switching back the other
         way. No status line: the cards below already say what each thread
         is doing.

         One destination, at every width, and deliberately so: this pane is
         looking under the hood of the main thread, and the main thread is
         where everything is driven from. The preview is a hop further out —
         you get there through the main agent, the same as everything else. -->
    <!-- On a phone this plate's job is done by the view strip above it: the
         switcher already says you are in Threads, and the memory and
         settings buttons sit at the strip's right end. -->
    <WorkspacePaneHeader
      class="max-md:hidden"
      title="Threads"
      :switches="[{
        id: 'chat',
        icon: 'fas fa-comments',
        label: 'Coordinator',
        count: store.waitingCheckIns.length,
        direction: 'back',
        desktopOnly: true,
      }, {
        id: 'memory',
        icon: 'fas fa-book-open',
        label: 'Project memory',
        iconOnly: true,
        fresh: store.memoryFresh,
        desktopOnly: true,
      }, {
        id: 'settings',
        icon: 'fas fa-gear',
        label: 'Workspace settings',
        iconOnly: true,
        desktopOnly: true,
      }]"
      @switch="onListSwitch"
    />

    <!-- Team view -->
    <div ref="listRoot" class="iw-scroll flex-1 min-h-0 overflow-y-auto px-2 py-2">
      <!-- Loading: the shape of the list, before the list -->
      <div v-if="store.instancesLoading && store.instances.length === 0" class="space-y-1.5 pt-1">
        <!-- The list's own silhouette — a mark on the left, two lines of text —
             so the pane does not jump when the real cards land. -->
        <div
          v-for="n in 3"
          :key="n"
          class="skeleton-card relative flex items-start gap-3 p-3 border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel)] rounded-[18px] overflow-hidden opacity-0"
          :style="{ '--stagger': `${n * 90}ms` }"
        >
          <span class="shrink-0 w-[2.125rem] h-[2.125rem] rounded-[10px] bg-sl-chip-bg"></span>
          <div class="flex-1 space-y-1.5">
            <div :class="[SKELETON_LINE, 'h-2']" :style="{ width: n === 2 ? '58%' : '72%' }"></div>
            <div :class="[SKELETON_LINE, 'h-1.5 opacity-[0.65]']" :style="{ width: n === 3 ? '34%' : '46%' }"></div>
          </div>
        </div>
        <p class="pt-1 text-center text-[12px] text-sl-faint">Loading agents…</p>
      </div>

      <template v-else>
        <!-- The summary: the one place the pane reports the whole fleet.
             How many threads are working, then what is waiting on you, by
             name and why, each opening its card in the inbox below. What
             finished since you last looked follows, so coming back starts
             with the news. -->
        <section
          v-if="hasThreads"
          class="desk-summary mb-3 px-3.5 py-3 rounded-[16px] text-sl-text"
          aria-label="Summary"
        >
          <div class="desk-summary__working flex items-center gap-2">
            <span
              v-if="workingCount > 0"
              class="iw-live"
              aria-hidden="true"
            ></span>
            <span
              v-else
              class="shrink-0 w-2 h-2 rounded-full bg-[color:var(--sl-line-strong)]"
              aria-hidden="true"
            ></span>
            <p class="text-[0.875rem] font-semibold leading-[1.4]">{{ workingLine }}</p>
          </div>

          <div class="desk-summary__waiting mt-1.5">
            <div class="flex items-center gap-2">
              <span
                :class="['shrink-0 w-2 h-2 rounded-full', needsYou.length > 0 ? 'bg-sl-wait' : 'bg-[color:var(--sl-line-strong)]']"
                aria-hidden="true"
              ></span>
              <p
                :class="['text-[0.875rem] font-semibold leading-[1.4]', needsYou.length > 0 ? 'text-sl-wait' : 'text-sl-muted']"
              >{{ waitingLine }}</p>
            </div>
            <ul v-if="needsYou.length > 0" class="mt-1.5 ml-4 flex flex-col gap-0.5">
              <li v-for="item in needsYou" :key="item.instance.id">
                <button
                  type="button"
                  class="desk-summary__ask iw-press w-full flex items-baseline gap-1.5 min-w-0 -mx-1.5 px-1.5 py-1 rounded-iw-xs text-left text-[0.8125rem] leading-[1.4]
                    hover:bg-sl-chip-bg focus-visible:![outline:none] focus-visible:shadow-iw-focus"
                  @click="showWaiting(item.instance)"
                >
                  <span class="shrink-0 max-w-[60%] truncate font-semibold">{{ item.instance.title || 'Untitled thread' }}</span>
                  <span class="min-w-0 truncate text-sl-muted">{{ item.reason }}</span>
                </button>
              </li>
            </ul>
          </div>

          <div v-if="awayThreads.length > 0" class="desk-summary__away mt-2.5 pt-2.5 border-t border-[color:var(--fm-panel-line)]">
            <p class="text-[0.75rem] font-semibold text-sl-muted">
              {{ awayThreads.length === 1 ? '1 thread finished while you were away' : `${awayThreads.length} threads finished while you were away` }}
            </p>
            <ul class="mt-1.5 flex flex-wrap gap-1.5">
              <li v-for="instance in awayThreads.slice(0, 4)" :key="instance.id">
                <button
                  type="button"
                  class="iw-press inline-flex items-center gap-1.5 max-w-[14rem] py-1 pl-1 pr-2.5 rounded-full bg-sl-chip-bg text-[0.75rem] font-medium hover:bg-[color:var(--sl-chip-bg-hover)] focus-visible:![outline:none] focus-visible:shadow-iw-focus"
                  @click="handleSelect(instance)"
                >
                  <i class="fas fa-check shrink-0 grid place-items-center w-4 h-4 rounded-full bg-[color:var(--fm-ok)] text-[0.5rem] leading-4 text-center text-white" aria-hidden="true"></i>
                  <span class="truncate">{{ instance.title || 'Untitled thread' }}</span>
                </button>
              </li>
            </ul>
          </div>
        </section>

        <!-- Needs you: every thread waiting on the user, as an inbox. A
             question can be answered right here with one tap; anything else
             (takes to pick from, a run that stopped) opens the thread. -->
        <template v-if="needsYou.length > 0">
          <div :class="HEAD">
            <span :class="[HEAD_LABEL, '!text-[color:var(--fm-ask)]']">Needs you</span>
            <span :class="HEAD_COUNT">{{ needsYou.length }}</span>
            <span :class="HEAD_RULE"></span>
          </div>
          <TransitionGroup tag="div" class="relative flex flex-col gap-2 mb-3" appear v-bind="LIST_MOTION">
            <ThreadCard
              v-for="(item, i) in needsYou"
              :key="item.instance.id"
              class="desk-ask"
              :data-thread-id="item.instance.id"
              :instance="item.instance"
              :active="item.instance.id === store.openedThreadId"
              :badge="badgeFor(item.instance)"
              :meta="timeAgo(item.instance.updatedAt)"
              :style="{ '--stagger': `${Math.min(i, 8) * 45}ms` }"
              @open="handleSelect(item.instance)"
              @retry="retry(item.instance)"
              @dismiss="discard(item.instance)"
            >
              <!-- A question is shown whole and, with set answers, can be
                   answered right here. -->
              <p
                v-if="item.checkIn"
                class="desk-ask__body mb-2 text-[0.8125rem] leading-[1.45] text-sl-text [overflow-wrap:anywhere]"
              >{{ item.checkIn.body }}</p>
              <QuestionChoices
                v-if="item.checkIn && item.checkIn.options && item.checkIn.options.length > 0"
                :options="item.checkIn.options"
                :visual="item.checkIn.visual || ''"
                @pick="store.answerCheckIn(item.checkIn!, $event)"
              />
            </ThreadCard>
          </TransitionGroup>
        </template>

        <!-- In progress: one painted tile per job at work, including the ones
             lined up behind another thread (their bar stays empty). -->
        <template v-if="inProgress.length > 0">
          <div :class="HEAD">
            <span :class="HEAD_LABEL">In progress</span>
            <span :class="HEAD_COUNT">{{ inProgress.length }}</span>
            <span :class="HEAD_RULE"></span>
          </div>
          <TransitionGroup tag="div" class="relative flex flex-col gap-2 mb-3" appear v-bind="LIST_MOTION">
            <ThreadCard
              v-for="(instance, i) in inProgress"
              :key="instance.id"
              :instance="instance"
              :active="instance.id === store.openedThreadId"
              :badge="badgeFor(instance)"
              :meta="timeAgo(instance.updatedAt)"
              :style="{ '--stagger': `${Math.min(i, 8) * 45}ms` }"
              @open="handleSelect(instance)"
            />
          </TransitionGroup>
        </template>

        <!-- Finished: closed by default, so the tab leads with what is
             still going. Its title opens it; then five at a time, newest
             first, with Load more for the next five. -->
        <template v-if="store.finishedThreads.length > 0">
          <button
            type="button"
            :class="[HEAD, 'desk-finished__toggle cursor-pointer bg-transparent [border:none] rounded-iw-sm group focus-visible:![outline:none] focus-visible:shadow-iw-focus']"
            :aria-expanded="finishedOpen"
            aria-controls="desk-finished-list"
            @click="toggleFinished"
          >
            <span :class="[HEAD_LABEL, 'group-hover:text-sl-text']">{{ THREAD_MODE_LABEL.finished }}</span>
            <span :class="HEAD_COUNT">{{ store.finishedThreads.length }}</span>
            <i
              class="fas fa-chevron-down text-[10px] text-sl-muted [transition:transform_var(--iw-dur-3)_var(--iw-ease-out)] motion-reduce:[transition:none]"
              :class="{ 'rotate-180': finishedOpen }"
              aria-hidden="true"
            ></i>
            <span :class="HEAD_RULE"></span>
          </button>
          <div v-if="finishedOpen" id="desk-finished-list" class="desk-finished">
            <TransitionGroup tag="div" :class="LIST" appear v-bind="LIST_MOTION">
              <ThreadCard
                v-for="(instance, i) in finishedShown"
                :key="instance.id"
                :instance="instance"
                :active="instance.id === store.openedThreadId"
                :unread="instance.hasUnread"
                :badge="badgeFor(instance)"
                :meta="timeAgo(instance.updatedAt)"
                :style="{ '--stagger': `${Math.min(i % FINISHED_PAGE, 8) * 45}ms` }"
                @open="handleSelect(instance)"
              />
            </TransitionGroup>
            <button
              v-if="finishedHidden > 0"
              type="button"
              class="desk-finished__more iw-press block mx-auto mt-2 mb-0 py-1 px-3 rounded-full text-[0.75rem] font-semibold text-sl-muted
                [transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out)]
                hover:bg-sl-chip-bg hover:text-sl-text
                focus-visible:![outline:none] focus-visible:shadow-iw-focus"
              @click="finishedLimit += FINISHED_PAGE"
            >
              Load more
            </button>
          </div>
        </template>

        <!-- Nothing at all yet: say what would put something here -->
        <!-- A plain panel: an empty crew reads as capacity rather than an
             error. -->
        <div
          v-if="!hasThreads"
          class="empty-plate iw-card mt-0.5 px-4 pt-4 pb-[1.125rem]"
        >
          <p :class="EMPTY_TITLE">No threads yet</p>
          <p class="mt-1 text-[0.8125rem] leading-[1.5] text-sl-muted">
            Tell the coordinator what you want, one thing after another — it
            starts a thread for each job and they work in parallel.
          </p>
        </div>

        <!-- History: archived threads, legacy chats, resolved tasks -->
        <template v-if="history.length> 0">
          <button
            type="button"
            :class="[
              HEAD,
              'group/head mt-3 rounded-iw-xs cursor-pointer [transition:background-color_var(--iw-dur-2)_var(--iw-ease-out)]',
              'hover:bg-sl-chip-bg focus-visible:![outline:none] focus-visible:shadow-iw-focus'
            ]"
            :aria-expanded="showHistory"
            @click="showHistory = !showHistory"
          >
            <i
              :class="[
                'fas fa-chevron-right text-[0.5625rem] text-sl-faint [transition:transform_var(--iw-dur-3)_var(--iw-ease-inout)]',
                showHistory && '[transform:rotate(90deg)]'
              ]"
            ></i>
            <span :class="[HEAD_LABEL, 'group-hover/head:text-sl-text']">History</span>
            <span :class="HEAD_COUNT">{{ history.length }}</span>
            <span :class="HEAD_RULE"></span>
          </button>
          <!-- Unfolds to its own height instead of appearing. Still behind
               v-if, so a collapsed History costs nothing until it is opened. -->
          <FoldTransition>
            <div v-if="showHistory" :class="LIST">
              <ThreadCard
                v-for="instance in history"
                :key="instance.id"
                class="opacity-[0.78] hover:opacity-100"
                :instance="instance"
                :active="instance.id === store.openedThreadId || instance.id === store.activeInstanceId"
                :meta="timeAgo(instance.updatedAt)"
                @open="handleSelect(instance)"
              />
            </div>
          </FoldTransition>
        </template>
      </template>
    </div>
    </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useAgentStore } from '../../../stores/agentStore'
// This pane's half of the workspace's shared motion + material vocabulary
// (see BuilderSidebarChat for why each pane imports it directly).
import '../../../styles/workspace.css'
import ThreadCard from '../../molecules/common/ThreadCard.vue'
import QuestionChoices from '../../molecules/chat/QuestionChoices.vue'
import WorkspacePaneHeader from '../../molecules/sidebar/WorkspacePaneHeader.vue'
import FoldTransition from '../../molecules/common/FoldTransition.vue'
import ThreadComposer from '../../molecules/sidebar/ThreadComposer.vue'
import ProjectMemoryPanel from '../../molecules/sidebar/ProjectMemoryPanel.vue'
import { timeAgo } from '../../../utils/projectMemory'
import { threadCardState, THREAD_CARD_LABEL } from '../../../utils/threadCardState'
import { threadMode, THREAD_MODE_LABEL } from '../../../stores/agentStore'
import { useWorkspaceSettings } from '../../../composables/useWorkspaceSettings'
import { ChatConversation } from '../../organisms/chat'
import type { AgentInstance, CheckInDto } from '../../../types/services'

const emit = defineEmits<{
  (e: 'collapse'): void
  /** A thread the user can actually talk in was clicked (a legacy chat, a
   *  stray lead) — the workspace flips the sidebar to chat for it. Threads
   *  never emit this: they open in place, right here. */
  (e: 'select', instanceId: string): void
}>()

const store = useAgentStore()
const listRoot = ref<HTMLElement | null>(null)

/* The cards carry their own transition (and position), so the list's
   motion classes outrank them with `!`. */
const LIST_MOTION = {
  // The delay is its own declaration (one value, the card's --stagger); the
  // [&] variant only places it after the shorthand.
  enterActiveClass:
    '![transition:opacity_var(--iw-dur-3)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-spring)] [&]:![transition-delay:var(--stagger,0ms)]',
  enterFromClass: 'opacity-0 [transform:translateY(-6px)_scale(0.97)]',
  leaveActiveClass:
    '!absolute left-0 right-0 ![transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-2)_var(--iw-ease-out)]',
  leaveToClass: 'opacity-0 [transform:scale(0.96)]',
  moveClass: '![transition:transform_var(--iw-dur-4)_var(--iw-ease-out)]',
}

/* A section's title: the home page's panel title — 13px, semibold, muted,
   sentence case — and its count. */
const HEAD = 'flex items-center gap-2 w-full pt-1.5 px-1.5 pb-2 text-left'
const HEAD_LABEL =
  'text-[0.8125rem] font-semibold text-sl-muted [transition:color_var(--iw-dur-2)_var(--iw-ease-out)]'
const HEAD_COUNT =
  'min-w-[1.25rem] text-center text-[0.75rem] font-semibold tabular-nums px-1.5 rounded-full bg-sl-chip-bg text-sl-muted leading-5 ' +
  '[transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out)]'
const HEAD_RULE = 'flex-1'

/* A section's cards: stacked with a small gap, the same cards the
   coordinator's chat shows. Relative, so a leaving card (taken out of flow)
   is placed inside it. */
const LIST = 'relative flex flex-col gap-2'

const EMPTY_TITLE = 'text-[0.875rem] font-semibold text-sl-text'

const SKELETON_LINE =
  'skeleton-line rounded-full bg-[length:200%_100%] ' +
  'bg-[linear-gradient(90deg,var(--sl-chip-bg)_0%,var(--sl-chip-bg-hover)_50%,var(--sl-chip-bg)_100%)]'
const { openSettings } = useWorkspaceSettings()
const showHistory = ref(false)
const opened = computed(() => store.openedThread)
const memoryOpen = ref(false)

/** Open the project memory (the phone's view strip has its button). A
 *  thread open in this pane is closed first, since it would cover the memory. */
function openMemory() {
  if (opened.value) closeOpened()
  memoryOpen.value = true
}

defineExpose({ openMemory })

function onListSwitch(id: string) {
  if (id === 'settings') openSettings()
  else if (id === 'memory') memoryOpen.value = true
  else emit('collapse')
}

const memoryStatus = computed(() => {
  if (!store.memory) return ''
  const updated = timeAgo(store.memory.updated_at)
  return updated ? `Shared by every thread · updated ${updated}` : 'Shared by every thread'
})

// Already newest-first. The coordinator's own chat is the chat pane, so it is
// deliberately absent here — this panel is only about the threads.
const activeAgents = computed(() => store.activeAgentInstances)
const history = computed(() => store.historyInstances)

/** Finished threads pile up, so their section starts closed. Opened, it
 *  shows five at a time, newest first; Load more adds the next five. */
const FINISHED_PAGE = 5
const finishedOpen = ref(false)
const finishedLimit = ref(FINISHED_PAGE)
const finishedHidden = computed(() => Math.max(0, store.finishedThreads.length - finishedLimit.value))

function toggleFinished() {
  finishedOpen.value = !finishedOpen.value
  // Closing and opening again starts back at the newest five.
  if (!finishedOpen.value) finishedLimit.value = FINISHED_PAGE
}

/** The three states a thread can be in, in the order Riley named them.
 *  Threads lined up behind other threads count as working (the plan is in
 *  motion); one on hold because a thread it waits on stopped is waiting. */
const heldWorking = computed(() => store.scheduledThreads.filter(i => threadMode(i) === 'working'))
const heldWaiting = computed(() => store.scheduledThreads.filter(i => threadMode(i) === 'waiting'))

const inProgress = computed(() => [...store.workingThreads, ...heldWorking.value])

const finishedShown = computed(() => store.finishedThreads.slice(0, finishedLimit.value))

/** Finished since the user last looked: the threads still marked unread. */
const awayThreads = computed(() => store.finishedThreads.filter(i => i.hasUnread))

/**
 * The "Needs you" inbox. A thread's open question (its check-in, the same
 * one the coordinator chat shows) can be answered from here; without one the
 * row says what the thread last said and opens it.
 */
const needsYou = computed(() =>
  [...store.waitingThreads, ...heldWaiting.value].map(instance => {
    const checkIn: CheckInDto | undefined = store.checkIns.find(
      c => c.kind === 'question' && instance.conversationId !== null && c.task.id === instance.conversationId
    )
    const held = !store.waitingThreads.includes(instance)
    const body =
      checkIn?.body ||
      (held ? 'On hold: a thread it waits on stopped.' : '') ||
      instance.lastMessagePreview ||
      'This thread is waiting on you.'
    return { instance, checkIn, body, reason: waitingReason(instance, checkIn, held) }
  })
)

/** Why a thread is waiting on you, in a few words for the summary. */
function waitingReason(instance: AgentInstance, checkIn: CheckInDto | undefined, held: boolean): string {
  if (held) return 'On hold: a thread it waits on stopped'
  if (checkIn || instance.reviewStatus === 'input') return 'Asked you a question'
  if (instance.reviewStatus === 'ready') return 'Has takes for you to pick from'
  if (instance.reviewStatus === 'failed') return 'Stopped. Try again or discard it'
  return 'Waiting on you'
}

const workingCount = computed(() => inProgress.value.length)

const workingLine = computed(() => {
  const n = workingCount.value
  if (n === 0) return 'No threads working'
  return n === 1 ? '1 thread working' : `${n} threads working`
})

const waitingLine = computed(() => {
  const n = needsYou.value.length
  if (n === 0) return 'Nothing waiting on you'
  return n === 1 ? '1 waiting on you' : `${n} waiting on you`
})

/** A waiting thread in the summary: bring its card in the inbox into view,
 *  where it can be answered, and give it a brief flash so the eye lands. */
function showWaiting(instance: AgentInstance) {
  const id = String(instance.id)
  const card = Array.from(listRoot.value?.querySelectorAll<HTMLElement>('[data-thread-id]') ?? [])
    .find(el => el.dataset.threadId === id)
  if (!card) {
    void handleSelect(instance)
    return
  }
  card.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  card.classList.remove('desk-ask--flash')
  void card.offsetWidth
  card.classList.add('desk-ask--flash')
}

const hasThreads = computed(
  () => inProgress.value.length + needsYou.value.length + store.finishedThreads.length > 0
)

/**
 * Parallel takes on one brief share a variant group. A card that is one of
 * several says so — otherwise accepting the first one looks like the only
 * option. Ungrouped tasks report a count of 1 and render no marker.
 */
const variantPlaces = computed(() => {
  const groups = new Map<string, string[]>()
  for (const instance of activeAgents.value) {
    if (!instance.variantGroup) continue
    const ids = groups.get(instance.variantGroup) ?? []
    ids.push(instance.id)
    groups.set(instance.variantGroup, ids)
  }
  return groups
})

function variantPlace(instance: AgentInstance): { index: number; count: number } {
  const siblings = instance.variantGroup ? variantPlaces.value.get(instance.variantGroup) : undefined
  if (!siblings || siblings.length < 2) return { index: 1, count: 1 }
  return { index: siblings.indexOf(instance.id) + 1, count: siblings.length }
}

/** The open thread's own header line — the same wording its card uses, and
 *  only while it is resting. What a running thread is doing is narrated at
 *  the foot of its transcript instead, where the work itself is. */
const openedStatus = computed(() => {
  const instance = opened.value
  if (!instance) return ''
  if (instance.isProcessing) return ''
  return THREAD_CARD_LABEL[threadCardState(instance)]
})

/** The job panel's line: the brief in the user's own words. */
const openedBrief = computed(() => {
  const instance = opened.value
  if (!instance) return ''
  return instance.brief || instance.overview || instance.title || 'Untitled thread'
})

/** …and the dot that leads it, keyed the same way its card is. Never
 *  'working': there is no line here while a run is live. */
const openedState = computed<'waiting' | 'idle'>(() =>
  opened.value && threadMode(opened.value) === 'waiting' ? 'waiting' : 'idle'
)

/** "2/3" on one of several takes on the same brief; nothing otherwise. */
function badgeFor(instance: AgentInstance): string {
  const place = variantPlace(instance)
  return place.count > 1 ? `${place.index}/${place.count}` : ''
}

/** Run a failed thread again, from its card. */
function retry(instance: AgentInstance) {
  if (instance.conversationId != null) store.retryTask(instance.conversationId)
}

/** Discard a failed thread, freeing what its run was holding. */
async function discard(instance: AgentInstance) {
  try {
    await store.dismissTaskInstance(instance.id)
  } catch (e) {
    console.error('Failed to discard thread', e)
  }
}

/**
 * A card was clicked. A thread opens in place, so the user stays in this
 * pane and the main thread keeps its place. History also holds threads the
 * user can still talk in (legacy chats, a stray second lead) — those have a
 * composer, so they still belong in the chat pane.
 */
async function handleSelect(instance: AgentInstance) {
  if (instance.kind === 'task') {
    await store.openThread(instance.id)
    return
  }
  emit('select', instance.id)
  await store.switchInstance(instance.id)
}

function closeOpened() {
  void store.openThread(null)
}

/** A dispatch card inside a thread's transcript: follow it in place. */
async function openByConversation(conversationId: number) {
  const instance = store.instances.find(i => i.conversationId === conversationId)
  if (instance) await store.openThread(instance.id)
}
</script>

<style scoped>
/* Keyframed motion only: scoped keyframe names can't be reached from a
   utility. */

/* The job panel's bar while the thread runs: a short ink stroke that keeps
   moving (the same bar the In progress tiles carry). */
.thread-job__bar i {
  width: 38%;
  animation: job-run 1.6s ease-in-out infinite;
}

@keyframes job-run {
  from { transform: translateX(-100%); }
  to { transform: translateX(265%); }
}

/* While you were away: the thread card's own surface (ThreadCard.vue), so
   the Threads tab reads like the chat. */
.desk-summary {
  border: 1px solid rgba(20, 20, 30, 0.075);
  background: linear-gradient(180deg, #ffffff 0%, #fbfbfc 100%);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.9),
    0 1px 1px rgba(20, 20, 40, 0.03),
    0 6px 18px -12px rgba(20, 20, 40, 0.22);
}

.dark .desk-summary {
  border-color: rgba(255, 255, 255, 0.07);
  background: linear-gradient(180deg, #202026 0%, #1b1b1f 100%);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04), 0 8px 20px -14px rgba(0, 0, 0, 0.6);
}

/* A waiting thread picked from the summary: its inbox card glows once in
   the asking colour, so the eye lands on it. */
.desk-ask--flash {
  animation: desk-ask-flash 1.2s var(--iw-ease-out) both;
}

@keyframes desk-ask-flash {
  0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--sl-wait) 0%, transparent); }
  25% { box-shadow: 0 0 0 3px color-mix(in srgb, var(--sl-wait) 45%, transparent); }
  100% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--sl-wait) 0%, transparent); }
}

@media (prefers-reduced-motion: reduce) {
  .desk-ask--flash { animation: none; }
}

/* The pane settling into "nothing running" should feel like the list coming
   to rest, not like an error state flashing up. */
.empty-plate {
  animation: plate-in var(--iw-dur-4) var(--iw-ease-out) both;
}

@keyframes plate-in {
  from { opacity: 0; transform: translateY(-4px); }
  to { opacity: 1; transform: none; }
}

.skeleton-card {
  animation: skeleton-in var(--iw-dur-3) var(--iw-ease-out) both;
  animation-delay: var(--stagger, 0ms);
}

.skeleton-line {
  animation: skeleton-sweep 1.6s ease-in-out infinite;
}

@keyframes skeleton-sweep {
  from { background-position: 200% 0; }
  to { background-position: -200% 0; }
}

@keyframes skeleton-in {
  from { opacity: 0; transform: translateY(3px); }
  to { opacity: 1; transform: none; }
}

@media (prefers-reduced-motion: reduce) {
  .thread-job__bar i,
  .skeleton-line,
  .skeleton-card,
  .empty-plate {
    animation: none;
  }

  .skeleton-card,
  .empty-plate {
    opacity: 1;
  }

  .thread-job__bar i {
    width: 55%;
    opacity: 0.55;
  }
}
</style>
