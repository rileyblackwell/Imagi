<!--
  WorkspaceSettings.vue — the workspace's settings panel.

  Opened from the gear in either pane's header. The settings you reach for
  while building, without leaving the workspace: the models new coordinators
  and threads start on, what this project's threads always check, your AI accounts, this week's usage, and your account
  (plan, theme, and the way to the rest of Settings).

  Models, AI accounts and usage are the same pieces Settings shows, so the
  two always agree. Tabs sit in a column on the left; below sm they become a
  row that scrolls sideways.
-->
<template>
  <Teleport to="body">
    <!-- The overlay fades and the panel scales up from 96%. -->
    <Transition
      enter-active-class="[transition:opacity_var(--iw-dur-2,0.2s)_ease] [&_.settings-panel]:[transition:transform_var(--iw-dur-2,0.2s)_ease,opacity_var(--iw-dur-2,0.2s)_ease] motion-reduce:[transition:none] motion-reduce:[&_.settings-panel]:[transition:none]"
      leave-active-class="[transition:opacity_var(--iw-dur-2,0.2s)_ease] [&_.settings-panel]:[transition:transform_var(--iw-dur-2,0.2s)_ease,opacity_var(--iw-dur-2,0.2s)_ease] motion-reduce:[transition:none] motion-reduce:[&_.settings-panel]:[transition:none]"
      enter-from-class="opacity-0 [&_.settings-panel]:[transform:scale(0.96)] [&_.settings-panel]:opacity-0"
      leave-to-class="opacity-0 [&_.settings-panel]:[transform:scale(0.96)] [&_.settings-panel]:opacity-0"
    >
      <div v-if="open" class="fixed inset-0 z-50 flex items-center justify-center p-4" @keydown.escape="closeSettings">
        <div class="absolute inset-0 bg-black/60 backdrop-blur-sm" @click="closeSettings" />

        <div
          ref="panel"
          role="dialog"
          aria-modal="true"
          aria-labelledby="workspace-settings-title"
          tabindex="-1"
          class="settings-panel iw-frame lit-box relative w-full max-w-2xl rounded-[20px] border border-[color:var(--fm-panel-line)] bg-[color:var(--fm-panel)] text-sl-text [box-shadow:0_1px_2px_rgba(0,0,0,0.06),0_30px_70px_-24px_rgba(0,0,0,0.45)] overflow-hidden focus:[outline:none]"
        >
          <div class="flex items-center justify-between gap-3 px-5 py-4 border-b border-[color:var(--fm-panel-line)]">
            <h2 id="workspace-settings-title" class="text-[1rem] font-semibold text-sl-text">
              Workspace settings
            </h2>
            <button
              type="button"
              class="iw-press w-8 h-8 inline-flex items-center justify-center rounded-full text-sl-faint hover:text-sl-text hover:bg-sl-chip-bg focus-visible:[outline:none] focus-visible:[box-shadow:var(--iw-focus-ring)]"
              aria-label="Close settings"
              @click="closeSettings"
            >
              <i class="fas fa-times text-sm"></i>
            </button>
          </div>

          <div class="sm:grid sm:grid-cols-[10.5rem_minmax(0,1fr)]">
            <div class="border-b sm:border-b-0 sm:border-r border-[color:var(--fm-panel-line)] px-3 py-2 sm:py-3">
              <div
                role="tablist"
                aria-label="Settings sections"
                class="flex gap-1 overflow-x-auto [scrollbar-width:none] sm:flex-col sm:overflow-visible"
                aria-orientation="vertical"
              >
                <button
                  v-for="tab in TABS"
                  :id="`settings-tab-${tab.id}`"
                  :key="tab.id"
                  type="button"
                  role="tab"
                  :aria-selected="current === tab.id"
                  :aria-controls="`settings-pane-${tab.id}`"
                  :tabindex="current === tab.id ? 0 : -1"
                  class="settings-tab iw-press shrink-0 flex items-center whitespace-nowrap rounded-[10px] h-9 px-3 text-[13px] text-left
                    [transition:background-color_var(--iw-dur-2,0.2s)_ease,color_var(--iw-dur-2,0.2s)_ease]
                    focus-visible:[outline:none] focus-visible:[box-shadow:var(--iw-focus-ring)]"
                  :class="current === tab.id
                    ? 'bg-sl-chip-bg text-sl-text font-semibold'
                    : 'text-sl-muted font-medium hover:text-sl-text hover:bg-sl-chip-bg'"
                  @click="current = tab.id"
                  @keydown="onTabKey"
                >
                  {{ tab.label }}
                </button>
              </div>
            </div>

            <div
              :id="`settings-pane-${current}`"
              role="tabpanel"
              :aria-labelledby="`settings-tab-${current}`"
              class="iw-scroll max-h-[min(36rem,calc(100dvh-11rem))] sm:h-[min(36rem,calc(100dvh-11rem))] overflow-y-auto px-5 py-4"
            >
              <template v-if="current === 'models'">
                <p class="m-0 mb-4 text-[12px] leading-[1.45] text-sl-muted">
                  What new coordinators and threads start on, in every project. You can still change one from its own text box.
                </p>
                <DefaultModelsForm />
              </template>

              <template v-else-if="current === 'checks'">
                <p class="m-0 mb-4 text-[12px] leading-[1.45] text-sl-muted">
                  Threads try their own work in the preview before they finish. Add anything they should always check in this project.
                </p>
                <ChecksForm />
              </template>

              <template v-else-if="current === 'ai-accounts'">
                <p class="m-0 mb-4 text-[12px] leading-[1.45] text-sl-muted">
                  Imagi builds with your own AI plan, so you don't pay twice.
                </p>
                <AiAccountList heading-tag="h3" return-to="/settings/ai-accounts" />
              </template>

              <template v-else-if="current === 'usage'">
                <UsageSummary />
              </template>

              <div v-else class="grid gap-4" data-testid="settings-account">
                <div v-if="auth.user" class="min-w-0">
                  <p class="m-0 text-[12px] text-sl-muted">Signed in as</p>
                  <p class="m-0 mt-0.5 text-[14px] font-semibold text-sl-text truncate">{{ auth.user.name || auth.user.username }}</p>
                  <p v-if="auth.user.email" class="m-0 text-[12px] text-sl-muted truncate">{{ auth.user.email }}</p>
                </div>

                <div class="flex items-center justify-between gap-3 pt-4 border-t border-t-[color:var(--fm-panel-line)]">
                  <div class="min-w-0">
                    <p class="m-0 text-[12px] text-sl-muted">Plan</p>
                    <p class="m-0 mt-0.5 text-[14px] font-semibold text-sl-text">{{ usage.plan ? usage.plan.name : '—' }}</p>
                  </div>
                  <router-link to="/payments/pricing" class="iw-btn iw-btn--quiet iw-press shrink-0" @click="closeSettings">
                    See plans
                  </router-link>
                </div>

                <div class="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-t-[color:var(--fm-panel-line)]">
                  <div class="min-w-0">
                    <p class="m-0 text-[13px] font-semibold text-sl-text">Theme</p>
                    <p class="m-0 mt-0.5 text-[12px] text-sl-muted">System follows your device.</p>
                  </div>
                  <ThemeToggle id-prefix="workspace-theme" label="Theme" />
                </div>

                <div class="pt-4 border-t border-t-[color:var(--fm-panel-line)]">
                  <p class="m-0 text-[12px] text-sl-muted">More in Settings</p>
                  <ul class="m-0 mt-2 p-0 list-none flex flex-wrap gap-2">
                    <li v-for="link in MORE" :key="link.section">
                      <router-link
                        :to="{ name: 'settings', params: { section: link.section } }"
                        class="iw-btn iw-btn--quiet iw-press"
                        @click="closeSettings"
                      >
                        {{ link.label }}
                      </router-link>
                    </li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'
import { useWorkspaceSettings } from '../../../composables/useWorkspaceSettings'
import { useAuthStore } from '@/shared/stores/auth'
import { useUsageStore } from '@/shared/stores/usage'
import { ThemeToggle } from '@/shared/components/atoms'
import AiAccountList from '@/apps/settings/components/AiAccountList.vue'
import UsageSummary from '@/apps/settings/components/UsageSummary.vue'
import ChecksForm from './ChecksForm.vue'
import DefaultModelsForm from './DefaultModelsForm.vue'
// The Frame panel and pill (.iw-frame, .iw-btn): teleported out of the
// workspace root, so it brings them.
import '../../../styles/workspace.css'

type TabId = 'models' | 'checks' | 'ai-accounts' | 'usage' | 'account'

const TABS: { id: TabId; label: string }[] = [
  { id: 'models', label: 'Models' },
  { id: 'checks', label: 'Checks' },
  { id: 'ai-accounts', label: 'AI accounts' },
  { id: 'usage', label: 'Usage' },
  { id: 'account', label: 'Account' },
]

/** The rest of Settings, one tap away. */
const MORE: { section: string; label: string }[] = [
  { section: 'profile', label: 'Profile' },
  { section: 'connectors', label: 'Connectors' },
  { section: 'security', label: 'Account and security' },
]

const { open, closeSettings } = useWorkspaceSettings()
const auth = useAuthStore()
const usage = useUsageStore()
const panel = ref<HTMLElement | null>(null)
const current = ref<TabId>('models')

/** Arrow keys move between tabs, as a tab list should. */
function onTabKey(event: KeyboardEvent) {
  const forward = ['ArrowDown', 'ArrowRight'].includes(event.key)
  const back = ['ArrowUp', 'ArrowLeft'].includes(event.key)
  if (!forward && !back) return
  event.preventDefault()
  const at = TABS.findIndex(t => t.id === current.value)
  const next = TABS[(at + (forward ? 1 : TABS.length - 1)) % TABS.length]
  if (!next) return
  current.value = next.id
  void nextTick(() => document.getElementById(`settings-tab-${next.id}`)?.focus())
}

// Focus moves into the dialog so Escape and Tab work from the first key; the
// plan name on Account comes from the usage store.
watch(
  open,
  isOpen => {
    if (!isOpen) return
    void nextTick(() => panel.value?.focus())
    if (!usage.plan && !usage.loading) void usage.fetchUsage()
  },
  { immediate: true },
)
</script>
