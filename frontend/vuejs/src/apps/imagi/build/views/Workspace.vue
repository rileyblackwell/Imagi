<!--
  Workspace.vue - Project Editing Interface

  This component is responsible for:
  1. Loading an existing project's files and data
  2. Chatting with the Imagi agent, which edits project files directly
-->
<template>
  <!-- .spotlight.frame-page puts the workspace in the site's Frame look (the
       tokens, type and ink buttons of shared/styles/frame.css); .iw-frame is
       the workspace's own layer on top (styles/workspace.css), which turns
       Spotlight's coral, glows and working blue into ink, green and grey. -->
  <div class="spotlight frame-page iw-frame workspace-root relative">
    <!-- Single confirm host for the whole workspace (useConfirm state is
         global): manager deletes and checkpoint restores both open this modal. -->
    <ConfirmModal
      :is-open="confirmModal.isModalOpen.value"
      :options="confirmModal.modalOptions.value"
      @confirm="confirmModal.handleConfirm"
      @cancel="confirmModal.handleCancel"
    />
    <!-- Opened from the gear in either pane's header -->
    <WorkspaceSettings />
    <DashboardLayout
      storage-key="builderWorkspaceSidebarCollapsed"
      aside-width-class="w-[22rem] max-md:w-full"
      content-offset-class="md:ml-[22rem]"
      app-shell
      hide-toggle-on-mobile
    >

      <!-- Sidebar Content: one pane at a time (the mobile pattern promoted
           to desktop) — the agent manager (team view) OR the active
           instance's chat. The preview lives in the main slot, so swapping
           panes never unmounts it. -->
      <template #sidebar-content="{ isSidebarCollapsed, setSidebarCollapsed }">
        <div v-if="!isSidebarCollapsed" class="h-full overflow-hidden flex flex-col">
          <!-- A phone's three views (coordinator, threads, preview), switched
               from a strip just under the top bar. The preview carries the
               same strip in the same place, so it stays put whichever view is
               showing. From md up the panes sit beside the preview and switch
               from their own headers, so this is phone-only.

               On the two panes the strip is also the pane's header: the
               pane's own controls (settings, and on Threads the project
               memory) sit at its right end, on the same row as the switcher,
               rather than on a second plate underneath it. -->
          <div class="ws-views-strip md:hidden flex-none flex items-center gap-1.5 px-3 py-2 border-b border-[color:var(--fm-panel-line)]">
            <WorkspaceViewSwitcher
              stretch
              snug
              class="flex-1 min-w-0"
              :current="mobileView(isSidebarCollapsed)"
              :coordinator-count="store.waitingCheckIns.length"
              :threads-count="store.workingAgentCount"
              @select="selectMobileView($event, setSidebarCollapsed)"
            />
            <button
              v-if="sidebarView === 'manager'"
              type="button"
              :class="['ws-strip-action', STRIP_ACTION]"
              aria-label="Project memory"
              title="Project memory"
              @click="managerRef?.openMemory()"
            >
              <span class="relative inline-flex items-center">
                <i class="fas fa-book-open text-[0.6875rem] opacity-70"></i>
                <span
                  v-if="store.memoryFresh"
                  class="absolute -top-0.5 -right-[3px] w-1.5 h-1.5 rounded-full bg-sl-cool [box-shadow:0_0_0_2px_rgba(var(--iw-surface),0.9)]"
                  aria-hidden="true"
                ></span>
              </span>
            </button>
            <button
              type="button"
              :class="['ws-strip-action', STRIP_ACTION]"
              aria-label="Workspace settings"
              title="Workspace settings"
              @click="openSettings"
            >
              <i class="fas fa-gear text-[0.6875rem] opacity-70"></i>
            </button>
          </div>
          <div class="flex-1 min-h-0 overflow-hidden">
          <!-- KeepAlive keeps the hidden pane's component state alive across
               swaps — most importantly the composer's typed-but-unsent draft,
               which a plain v-if unmount would silently destroy. -->
          <!-- out-in, so the two panes never overlap in the sidebar's clipped
               column. The leave is kept short and the enter carries the
               weight: the outgoing pane slips away, the incoming one settles.
               The ! beats the panes' own transition-colors. -->
          <Transition
            mode="out-in"
            enter-active-class="![transition:opacity_var(--iw-dur-2)_var(--iw-ease-out),transform_var(--iw-dur-3)_var(--iw-ease-out)]"
            leave-active-class="![transition:opacity_var(--iw-dur-1)_var(--iw-ease-out),transform_var(--iw-dur-1)_var(--iw-ease-out)]"
            enter-from-class="opacity-0 [transform:translateX(12px)_scale(0.995)]"
            leave-to-class="opacity-0 [transform:translateX(-10px)_scale(0.995)]"
          >
            <KeepAlive>
              <AgentManagerPanel
                v-if="sidebarView === 'manager'"
                key="manager"
                ref="managerRef"
                class="h-full w-full"
                @select="handleManagerSelect"
                @collapse="setSidebarView('chat')"
              />
              <BuilderSidebarChat
                v-else
                key="chat"
                ref="chatRef"
                class="h-full w-full"
                :on-prompt-submit="handlePrompt"
                :is-collapsed="false"
                :resolving-check-in="resolvingCheckIn"
                @toggle-manager="setSidebarView('manager')"
                @stop="handleStop"
                @restore-checkpoint="onRestoreCheckpoint"
                @check-in-accept="handleCheckInAccept"
                @check-in-dismiss="handleCheckInDismiss"
                @open-task="openThread"
              />
            </KeepAlive>
          </Transition>
          </div>
        </div>
      </template>

      <!-- Clean Main Content Area - fills the space below the navbar. Sized
           by the app-shell layout (h-full of the padded <main>) rather than a
           viewport calc, so it can never disagree with the shell and leave
           the page itself scrollable. -->
      <template #default="{ isSidebarCollapsed, setSidebarCollapsed }">
        <div class="flex flex-col w-full h-full overflow-hidden bg-canvas relative transition-colors duration-500">
          <!-- Enhanced Error State Display -->
          <WorkspaceError v-if="store.error" :error="store.error" @retry="retryProjectLoad" />

          <!-- Main Layout - embedded preview server. On mobile the browser pane
               is hidden (not unmounted, so the preview session stays warm)
               whenever the manager/chat overlay is open, so it can never peek
               out from behind that overlay. -->
          <div v-else class="flex-1 flex flex-col h-full min-h-0 overflow-hidden relative">
            <!-- paused mirrors the max-md:invisible class below: on mobile the
                 pane is hidden while the sidebar overlay is open, so frame
                 polling drops to a keep-alive. Desktop never pauses. -->
            <!-- On a phone the way back to the panes is the view switcher,
                 in the same strip under the top bar as on the panes; on
                 desktop the panes are beside the preview. -->
            <div
              v-if="isSidebarCollapsed"
              class="ws-views-strip md:hidden flex-none px-3 py-2 border-b border-[color:var(--fm-panel-line)]"
            >
              <WorkspaceViewSwitcher
                stretch
                :current="mobileView(isSidebarCollapsed)"
                :coordinator-count="store.waitingCheckIns.length"
                :threads-count="store.workingAgentCount"
                @select="selectMobileView($event, setSidebarCollapsed)"
              />
            </div>
            <!-- The live preview (the app itself in an iframe) where the
                 server has it on; the screenshot preview otherwise. -->
            <LivePreview
              v-if="projectId && previewMode === 'live'"
              ref="previewRef"
              :project-id="projectId"
              :paused="isMobile && !isSidebarCollapsed"
              :building="buildingHome"
              class="flex-1 min-h-0"
              :class="isSidebarCollapsed ? '' : 'max-md:invisible'"
              @errors-routed="handleErrorsRouted"
              @pick-element="handlePickElement($event, setSidebarCollapsed)"
            />
            <WorkspacePreview
              v-else-if="projectId && previewMode === 'stream'"
              ref="previewRef"
              :project-id="projectId"
              :paused="isMobile && !isSidebarCollapsed"
              class="flex-1 min-h-0"
              :class="isSidebarCollapsed ? '' : 'max-md:invisible'"
              @errors-routed="handleErrorsRouted"
            />
          </div>
        </div>
      </template>
    </DashboardLayout>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAgentStore } from '../stores/agentStore'
import { useBuilderMode } from '../composables/useBuilderMode'
import { useProjectStore } from '../stores/projectStore'
import { ProjectService } from '../services/projectService'
import { FileService } from '../services/fileService'
import { BuilderCreationService } from '../services/builderCreationService'
import { useAuthStore } from '@/shared/stores/auth'
import { useUsageStore } from '@/shared/stores/usage'
import { useNotification } from '@/shared/composables/useNotification'
import { useIsMobile } from '../composables/useWindowSize'
import WorkspaceViewSwitcher, { type WorkspaceView } from '../components/molecules/sidebar/WorkspaceViewSwitcher.vue'
import { LivePreviewService, type PreviewMode } from '../services/livePreviewService'
import { useConfirm } from '../composables/useConfirm'
import { useSidebarPane } from '../composables/useSidebarPane'
import { useAgentRun } from '../composables/useAgentRun'
import { useThreadNotifications } from '../composables/useThreadNotifications'
import { useWorkspaceSettings } from '../composables/useWorkspaceSettings'
// The pane-swap transition below is timed with the workspace's shared
// motion tokens, so this view loads them too.
import '../styles/workspace.css'

// Builder Components
import { DashboardLayout } from '@/shared/layouts'

// Atomic Components
import {
  LivePreview,
  WorkspaceError,
  WorkspacePreview,
  WorkspaceSettings,
} from '../components/organisms/workspace'
import BuilderSidebarChat from '../components/organisms/sidebar/BuilderSidebarChat.vue'
import AgentManagerPanel from '../components/organisms/sidebar/AgentManagerPanel.vue'
import ConfirmModal from '../components/organisms/modals/ConfirmModal.vue'
// Set component name
defineOptions({ name: 'Workspace' })

// Types
import type { AIMessage } from '../types/index'
import type { CheckInDto } from '../types/services'

const route = useRoute()
const router = useRouter()
const store = useAgentStore()
const { closeSettings, openSettings } = useWorkspaceSettings()

// The Threads pane; exposes openMemory for the phone strip's memory button.
const managerRef = ref<InstanceType<typeof AgentManagerPanel> | null>(null)

/* A control on the phone's view strip: the pane header's round icon button
   (WorkspacePaneHeader's SWITCH + SWITCH_ICON), a shade larger so it lines
   up with the switcher's 38px pill. */
const STRIP_ACTION = [
  'iw-press shrink-0 inline-flex items-center justify-center w-[2.375rem] h-[2.375rem] rounded-full border cursor-pointer',
  'border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel)] text-sl-muted',
  'hover:border-[color:var(--sl-line-strong)] hover:bg-[color:var(--fm-panel-tint)] hover:text-sl-text',
  '[transition:background-color_var(--iw-dur-2)_var(--iw-ease-out),border-color_var(--iw-dur-2)_var(--iw-ease-out),color_var(--iw-dur-2)_var(--iw-ease-out),box-shadow_var(--iw-dur-2)_var(--iw-ease-out)]',
  'focus-visible:![outline:none] focus-visible:[box-shadow:var(--iw-focus-ring)]',
]
const projectStore = useProjectStore()
const projectId = ref<string>('')
// Hosts the one ConfirmModal instance the whole workspace shares.
const confirmModal = useConfirm()
// The embedded preview pane; exposes reload.
const previewRef = ref<InstanceType<typeof WorkspacePreview> | InstanceType<typeof LivePreview> | null>(null)
// Which preview this deployment serves: remembered from last time so the
// pane can mount at once, then confirmed with the server.
const previewMode = ref<PreviewMode>(rememberedPreviewMode())
function rememberedPreviewMode(): PreviewMode {
  try {
    return localStorage.getItem('imagi_preview_mode') === 'live' ? 'live' : 'stream'
  } catch {
    return 'stream'
  }
}
async function confirmPreviewMode() {
  try {
    const mode = await LivePreviewService.mode()
    previewMode.value = mode
    try {
      localStorage.setItem('imagi_preview_mode', mode)
    } catch {
      // storage may be unavailable
    }
  } catch {
    // keep the remembered mode
  }
}
// The first build is still writing the home page. Polled briskly, since the
// founder is watching for the moment it lands.
const buildingHome = ref(false)
const FIRST_BUILD_POLL_MS = 250
let firstBuildTimer: number | null = null
let firstBuildProject = ''

function stopWatchingFirstBuild() {
  if (firstBuildTimer) window.clearTimeout(firstBuildTimer)
  firstBuildTimer = null
}

async function watchFirstBuild(id: string) {
  stopWatchingFirstBuild()
  firstBuildProject = id
  try {
    const status = await ProjectService.getProjectStatus(id)
    if (firstBuildProject !== id) return
    buildingHome.value = status.generation_status === 'generating'
  } catch (e) {
    // Never trap the user behind the notice: open the app as it is.
    console.warn('Could not check the first build; showing the app as it is:', e)
    buildingHome.value = false
  }
  if (buildingHome.value && firstBuildProject === id) {
    firstBuildTimer = window.setTimeout(() => void watchFirstBuild(id), FIRST_BUILD_POLL_MS)
  }
}

// A new project opens here straight from Create, while its first build is
// still writing the home page. The preview says so and opens the app the
// moment it lands; everything else in the workspace loads meanwhile.
watch(projectId, (id) => {
  if (id) void watchFirstBuild(id)
  else stopWatchingFirstBuild()
})

// The chat panel; exposes setPromptText for the checkpoint-restore flow.
const chatRef = ref<InstanceType<typeof BuilderSidebarChat> | null>(null)
const {
  loadModels,
} = useBuilderMode()

// Which pane fills the sidebar — the agent manager (team view) or the active
// instance's chat, never both. The preview is not a third pane: it is what the
// main content area shows, so "go there" is "collapse the sidebar". isMobile is
// only used to park the preview's polling while the sidebar covers it.
const { isMobile } = useIsMobile()
const {
  sidebarView,
  setSidebarView,
  showPreview,
  showPane,
} = useSidebarPane()

/** The phone's view switcher. Which view is showing is read off the two
 *  facts the workspace already keeps (the sidebar's pane, and whether the
 *  sidebar covers the preview), and choosing one goes through the same
 *  writers the panes use, so there is no second piece of state to drift. */
function mobileView(isSidebarCollapsed: boolean): WorkspaceView {
  if (isSidebarCollapsed) return 'preview'
  return sidebarView.value === 'manager' ? 'threads' : 'coordinator'
}

function selectMobileView(view: WorkspaceView, setSidebarCollapsed: (collapsed: boolean) => void) {
  if (view === 'preview') showPreview(setSidebarCollapsed)
  else showPane(view === 'threads' ? 'manager' : 'chat', setSidebarCollapsed)
}

/** A conversation the user can talk in was clicked in the manager — open it
 *  in the chat pane. Threads don't come through here: they open inside the
 *  Threads pane itself.
 *  The 'select' emit is the ONLY path that flips the pane to chat: the
 *  active instance also changes programmatically (archive/delete falling
 *  back to the lead, loadInstances regenerating local ids), and those must
 *  never yank the user out of the manager mid-triage. */
function handleManagerSelect() {
  setSidebarView('chat')
}

/** Open a thread from the coordinator chat (a dispatch card, a check-in's
 *  open arrow). It opens in the Threads pane, so the coordinator chat stays
 *  exactly where the user left it — draft and all. */
async function openThread(conversationId: number) {
  const instance = store.instances.find(i => i.conversationId === conversationId)
  if (!instance) return
  setSidebarView('manager')
  await store.openThread(instance.id)
}

/** An accepted task's worktree just merged into the canonical tree —
 *  refresh everything that mirrors it (same pattern as a checkpoint restore). */
async function handleTaskAccepted() {
  await loadProjectFiles(true)
  previewRef.value?.reload()
}

// --- Check-in queue (background agents reporting into the main thread) ---

const resolvingCheckIn = ref(false)

/** Turn a review failure into something a founder can act on. Mirrors the
 *  manager panel's wording — the same backend contracts surface in both. */
function describeReviewError(e: unknown): string {
  const response = (e as any)?.response
  if (response?.status === 409 && response?.data?.error === 'merge_conflict') {
    return 'This work no longer applies cleanly to your app — your project changed underneath it. Discard it and ask again.'
  }
  if (response?.status === 409 && response?.data?.error === 'stale_base') {
    return 'Your project was restored to an earlier version after this work was done, so adding it would undo that restore. Discard it and ask again.'
  }
  if (response?.status === 409 && response?.data?.error === 'already_accepted') {
    return 'This work is already part of your app.'
  }
  if (response?.status === 409) {
    return 'An agent is still working on this project — wait for it to finish or stop it.'
  }
  return e instanceof Error && e.message ? e.message : 'Something went wrong — try again.'
}

/** Merge a finished background task's work, straight from the queue. */
async function handleCheckInAccept(checkIn: CheckInDto) {
  const instance = store.instances.find(i => i.conversationId === checkIn.task.id)
  if (!instance || resolvingCheckIn.value) return
  const { showNotification } = useNotification()
  resolvingCheckIn.value = true
  try {
    await store.acceptTaskInstance(instance.id)
    await handleTaskAccepted()
    showNotification({
      type: 'success',
      message: `"${instance.title || 'The task'}" is now part of your app.`,
      duration: 3000
    })
  } catch (e) {
    showNotification({ type: 'error', message: describeReviewError(e), duration: 6000 })
  } finally {
    resolvingCheckIn.value = false
  }
}

/** Discard a background task's work without merging it.
 *
 *  Two cards reach here. A 'ready' card is a decision about finished work, so
 *  it is confirmed first. An 'error' card is a task whose run died: there is
 *  no work to weigh up, and dismissing it is what frees the worktree it is
 *  still holding, so it goes through unconfirmed — a modal asking whether to
 *  discard work that was never produced would only be confusing. */
async function handleCheckInDismiss(checkIn: CheckInDto) {
  const instance = store.instances.find(i => i.conversationId === checkIn.task.id)
  if (!instance || resolvingCheckIn.value) return
  const { showNotification } = useNotification()
  if (checkIn.kind !== 'error') {
    const confirmed = await confirmModal.confirm({
      title: 'Discard This Work',
      message: `Discard what "${instance.title || 'this task'}" built? Its changes never touch your app. The conversation stays in your Threads list.`,
      confirmText: 'Discard',
      cancelText: 'Cancel',
      type: 'warning'
    })
    if (!confirmed) return
  }
  resolvingCheckIn.value = true
  try {
    await store.dismissTaskInstance(instance.id)
  } catch (e) {
    showNotification({ type: 'error', message: describeReviewError(e), duration: 6000 })
  } finally {
    resolvingCheckIn.value = false
  }
}

// Inline per-message checkpoint restore (the Cursor rewind flow): rewind the
// project files AND the conversation to the moment before a user message was
// sent, then hand the message text back to the composer for editing.
async function onRestoreCheckpoint(message: AIMessage) {
  const instance = store.activeInstance
  if (!instance || !message.dbId || !message.checkpoint) return
  const { showNotification } = useNotification()
  // Same canonical-tree rule as version restore: only chat/lead runs edit
  // the canonical tree, so only they block the rewrite — parallel task runs
  // are isolated in their own worktrees.
  if (store.instances.some(i => i.kind !== 'task' && i.isProcessing)) {
    showNotification({
      type: 'info',
      message: 'The agent is still working — wait for it to finish (or stop it) before restoring.',
      duration: 4000
    })
    return
  }
  const confirmed = await confirmModal.confirm({
    title: 'Restore checkpoint',
    message: 'Your app\'s files and this conversation will go back to the moment before this message was sent. Later messages will be removed, and the message returns to the composer for editing.',
    confirmText: 'Restore',
    cancelText: 'Cancel',
    type: 'warning'
  })
  if (!confirmed) return
  try {
    const prompt = await store.restoreToCheckpoint(instance.id, message)
    if (prompt === null) {
      throw new Error('Restore failed')
    }
    // The working tree changed wholesale — refresh everything that mirrors it.
    await loadProjectFiles(true)
    chatRef.value?.setPromptText(prompt)
    showNotification({
      type: 'success',
      message: 'Restored — your app and conversation are back to that point.',
      duration: 3000
    })
    previewRef.value?.reload()
  } catch (e) {
    const status = (e as any)?.response?.status ?? (e as any)?.status
    showNotification({
      type: status === 409 ? 'info' : 'error',
      message: status === 409
        ? 'Another agent is still working on this project — wait for it to finish or stop it.'
        : `Could not restore: ${e instanceof Error ? e.message : 'Unknown error'}`,
      duration: 5000
    })
  }
}

// The send path: one agent run per prompt (see useAgentRun).
const { handlePrompt } = useAgentRun(projectId)

// A thread that starts waiting on the user says so wherever they are.
useThreadNotifications()

function handleStop() {
  const instance = store.activeInstance
  if (instance) store.abortInstanceRun(instance.id)
}

/** The app reported errors and the server sent them on to be fixed, with
 *  nobody pressing anything: show the agent that took them working. The
 *  coordinator's run happens on the server, so its chat follows it there
 *  and loads the reply (and any thread it starts) when it ends. */
function handleErrorsRouted(routing: { to: 'thread' | 'coordinator'; conversation_id: number }) {
  const instance = store.instances.find(i => i.conversationId === routing.conversation_id)
  if (!instance) {
    if (routing.to === 'thread') void store.adoptThread(routing.conversation_id)
    return
  }
  if (instance.isProcessing) return
  store.setInstanceProcessing(instance.id, true)
  store.followRunOnServer(instance.id)
}

/** An element picked in the live preview: context for the next message to
 *  the coordinator. The pick lands in the coordinator's composer whichever
 *  pane was showing, so the chat is brought into view first (the Threads pane,
 *  a collapsed sidebar, a phone showing the preview). The chat pane mounts
 *  after the outgoing pane's leave transition, so the text waits for it. */
const pendingPicks: string[] = []
function handlePickElement(text: string, setSidebarCollapsed: (collapsed: boolean) => void) {
  pendingPicks.push(text)
  showPane('chat', setSidebarCollapsed)
  flushPicks()
}
function flushPicks() {
  const chat = chatRef.value
  if (!chat || !pendingPicks.length) return
  chat.appendPromptText(pendingPicks.splice(0).join('\n'))
}
watch(chatRef, flushPicks, { flush: 'post' })

// Ensure default apps exist for every new project
async function ensureDefaultApps() {
  try {
    // Call the backend API to ensure default apps exist
    const result = await BuilderCreationService.ensureDefaultApps(projectId.value)

    if (result.success) {
      
      // Reload project files to show any newly created default apps
      await loadProjectFiles(true)
      
      const { showNotification } = useNotification()
      if (result.created_apps && result.created_apps.length > 0) {
        showNotification({
          type: 'success',
          message: `Created ${result.created_apps.length} default app(s): ${result.created_apps.join(', ')}`,
          duration: 3000
        })
      }
    } else {
      console.error('[Workspace] Failed to ensure default apps:', result.error)
      const { showNotification } = useNotification()
      showNotification({
        type: 'warning',
        message: 'Some default apps may not have been created. Check console for details.',
        duration: 4000
      })
    }
  } catch (e) {
    console.error('[Workspace] Error ensuring default apps:', e)
    const { showNotification } = useNotification()
    showNotification({
      type: 'error',
      message: 'Error creating default apps. Please try refreshing.',
      duration: 5000
    })
  }
}

// Retry loading the project when user clicks retry button
async function retryProjectLoad() {
  // Clear any existing error state
  store.setError(null)
  
  try {
    // Retry loading the project
    await projectStore.fetchProject(projectId.value)
    
    // If successful, reload the workspace data
    await loadModels()
    // Force refresh files when retrying to ensure we get the latest state
    await loadProjectFiles(true)
    // Ensure default apps exist after retry load
    await ensureDefaultApps()

    // loadInstances rebuilds instances under fresh local ids, which would
    // orphan any in-flight stream still keyed to the old ones.
    store.abortAllRuns()
    await store.loadInstances(projectId.value)

    const active = store.activeInstance
    if (active && !active.selectedModelId && store.availableModels && store.availableModels.length > 0) {
      const defaultModel = store.availableModels.find(m => m.default)
        || store.availableModels[0];
      if (defaultModel) {
        store.setInstanceModel(active.id, defaultModel.id)
      }
    }
  } catch (error: any) {
    console.error('Error retrying project load:', error)
    store.setError(`Failed to load project: ${error.message || 'Unknown error'}`)
  }
}

// Helper function to load project files
async function loadProjectFiles(force = false) {
  try {
    // Always reload files when force is true, or when files haven't been loaded yet
    if (!force && store.files && store.files.length > 0) {
      console.debug('Using existing files from store, skipping API call')
      return store.files
    }
    
    console.debug('Loading project files from backend API...')
    const files = await FileService.getProjectFiles(projectId.value)
    if (Array.isArray(files)) {
      // Use the setFiles method to avoid type issues with $patch
      if (typeof store.setFiles === 'function') {
        // Cast the files to the expected type if needed
        store.setFiles(files as any)
        console.debug(`Loaded ${files.length} files from backend`)
      } else {
        console.error('setFiles method not available on store')
      }
      return files
    } else {
      console.error('Project files data is not an array:', files)
      return []
    }
  } catch (error) {
    console.error('Error loading project files:', error)
    return []
  }
}

// Lifecycle hooks
onMounted(async () => {
  void confirmPreviewMode()
  // Queued prompts (typed mid-run) re-enter through the normal prompt path
  // when the blocking run finishes; the store skips this after a user stop.
  store.setQueuedPromptSender((instanceId, queuedText) => {
    void handlePrompt(queuedText, instanceId)
  })

  // Background task runs are shown through the same path, targeted at the
  // task's instance. The server starts every thread run itself (dispatched
  // briefs, forwarded follow-ups, the user's own messages); this only watches.
  store.setTaskRunner((instanceId, taskPrompt) => {
    void handlePrompt(taskPrompt, instanceId)
  })

  // A subagent merged its work into the project while the user was doing
  // something else: the file tree and the preview are showing the app as it
  // was, so bring both up to date.
  store.setTaskAppliedHandler(() => {
    void handleTaskAccepted()
  })

  // Get project name from route params (URL slug)
  const projectNameSlug = String(route.params.projectName)
  
  try {
    // Get stores for easier access
    const usageStore = useUsageStore();
    const authStore = useAuthStore();
    
    // Create a shared request cache to prevent duplicate calls
    const requestCache = new Map<string, Promise<any>>();
    
    // Helper function to deduplicate API calls
    const executeOnce = async (key: string, apiCall: () => Promise<any>) => {
      // Check if this API call is already in progress
      if (requestCache.has(key)) {
        console.debug(`Using existing API call promise for: ${key}`);
        return requestCache.get(key);
      }
      
      // Start a new API call and track it
      const promise = apiCall();
      requestCache.set(key, promise);
      
      try {
        // Execute the API call and return its result
        return await promise;
      } finally {
        // Remove the API call from tracking after completion
        setTimeout(() => {
          requestCache.delete(key);
        }, 100); // Short delay to prevent race conditions
      }
    };
    
    // First, verify authentication only once
    await executeOnce('verifyAuth', () => authStore.validateAuth());
    
    // Load projects list to find the project by slug
    await executeOnce('fetchProjects', () => projectStore.fetchProjects());
    
    // Find the project by slug. The list above can come from this browser's
    // cache, which misses a project made elsewhere (another device, the iOS
    // app), so ask the server once more before giving up on the address.
    let foundProject = projectStore.getProjectBySlug(projectNameSlug);
    if (!foundProject) {
      await projectStore.fetchProjects(true);
      foundProject = projectStore.getProjectBySlug(projectNameSlug);
    }
    
    if (!foundProject) {
      console.error('Project not found for slug:', projectNameSlug);
      const { showNotification } = useNotification();
      showNotification({
        type: 'error',
        message: `Project "${projectNameSlug}" not found.`,
        duration: 3000
      });
      router.replace({ name: 'projects' });
      return;
    }
    
    // Set the project ID from the found project
    projectId.value = String(foundProject.id);

    // Critical request - project must be loaded first and only once
    try {
      const project = await executeOnce('fetchProject', () => {
        // Directly return the API call result, don't wrap in another promise
        return projectStore.fetchProject(projectId.value);
      });
      
      // Set project ID in store only after project data is loaded
      if (project && typeof store.setProjectId === 'function') {
        store.setProjectId(projectId.value);
        
        // Now load models and files in sequence - files depend on project data
        // IMPORTANT: We DON'T use Promise.all here to prevent race conditions
        // between file fetching and the project data
        await executeOnce('loadModels', loadModels);
        // Force fresh file load on initial page load to always get latest files including initial home view
        await executeOnce('loadProjectFiles', () => loadProjectFiles(true));
        // Ensure default apps are present for new/empty projects
        await ensureDefaultApps()

        // Load agent instances for this project (creates a starter instance if none)
        await executeOnce('loadInstances', () => store.loadInstances(projectId.value))

        // Fetch the plan's usage windows once at startup; runs refresh them.
        executeOnce('fetchUsage', () => usageStore.fetchUsage())
          .catch(err => console.error('Error fetching usage status:', err));

        // Ensure active instance has a model selected
        const active = store.activeInstance
        if (active && !active.selectedModelId && store.availableModels && store.availableModels.length > 0) {
          const defaultModel = store.availableModels.find(m => m.default)
            || store.availableModels[0];
          if (defaultModel) {
            store.setInstanceModel(active.id, defaultModel.id)
          }
        }
      } else {
        console.error('Failed to load project or set project ID');
        // Don't redirect - let the workspace show an error state
      }
    } catch (projectError: any) {
      console.error('Error loading project:', projectError);
      
      // Handle specific cases for missing projects
      if (projectError.message?.includes('Project not found') ||
          projectError.response?.status === 404) {
        console.log('Project not found - redirecting to dashboard');

        // Show a notification but redirect to dashboard to prevent further errors
        const { showNotification } = useNotification();
        showNotification({
          type: 'warning',
          message: 'Project not found. This project may have been deleted. Redirecting to dashboard...',
          duration: 4000
        });
        
        // Redirect to dashboard to prevent further 404 errors
        setTimeout(() => {
          router.push({ name: 'projects' });
        }, 1500); // Give user time to read the notification
        
        // Set the workspace to an error state
        store.setError('Project not found. Redirecting to dashboard...');
      } else {
        // For other errors, stay on the page and show an error state
        console.error('Unexpected error during project initialization:', projectError);
        store.setError(`Error loading project: ${projectError.message || 'Unknown error'}`);
        
        // Show notification for other errors
        const { showNotification } = useNotification();
        showNotification({
          type: 'error',
          message: `Failed to load project: ${projectError.message || 'Unknown error'}`,
          duration: 5000
        });
      }
    }
  } catch (error) {
    console.error('Error initializing workspace:', error);
  }
})

// Watch for route parameter changes (e.g., if user navigates to different project)
watch(
  () => route.params.projectName,
  async (newProjectName, oldProjectName) => {
    if (newProjectName && newProjectName !== oldProjectName) {
      console.debug('Workspace: Project name changed in route:', { oldProjectName, newProjectName })
      
      // Find the new project by slug
      const foundProject = projectStore.getProjectBySlug(String(newProjectName));
      
      if (!foundProject) {
        // Try to load projects and search again
        await projectStore.fetchProjects(true);
        const retryProject = projectStore.getProjectBySlug(String(newProjectName));
        
        if (!retryProject) {
          const { showNotification } = useNotification();
          showNotification({
            type: 'error',
            message: `Project "${newProjectName}" not found.`,
            duration: 3000
          });
          router.replace({ name: 'projects' });
          return;
        }
        
        projectId.value = String(retryProject.id);
        return;
      }
      
      const newProjectId = String(foundProject.id);

      // Update the project ID and reload
      projectId.value = newProjectId
      // Could add logic here to reload the project if needed
    }
  },
  { immediate: false } // Don't run immediately since onMounted handles the initial load
)

onBeforeUnmount(() => {
  stopWatchingFirstBuild()
  firstBuildProject = ''
  // The panel's open flag outlives the view; leaving the workspace shuts it.
  closeSettings()
  // These close over this view's handlePrompt; they must not outlive it.
  store.setQueuedPromptSender(null)
  store.setTaskRunner(null)
  store.setTaskAppliedHandler(null)
  // The check-in queue only matters while the workspace is open.
  store.stopCheckInPolling()
  // Conversations are persisted server-side; no local cleanup needed.
  store.setError(null)
})
</script>

<style scoped>
/* Scrollbar pseudo-elements have no utility form. */
:deep(::-webkit-scrollbar) {
  width: 8px;
}

:deep(::-webkit-scrollbar-track) {
  background: transparent;
}

:deep(::-webkit-scrollbar-thumb) {
  background: rgba(0, 0, 0, 0.12);
  border-radius: 4px;
  transition: background 0.2s ease;
}

:deep(::-webkit-scrollbar-thumb:hover) {
  background: rgba(0, 0, 0, 0.2);
}

:root.dark :deep(::-webkit-scrollbar-thumb) {
  background: rgba(255, 255, 255, 0.12);
}

:root.dark :deep(::-webkit-scrollbar-thumb:hover) {
  background: rgba(255, 255, 255, 0.2);
}
</style>
