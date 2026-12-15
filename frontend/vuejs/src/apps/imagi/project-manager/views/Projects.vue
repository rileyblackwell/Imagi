<!--
  Projects.vue — the projects page (/imagi/projects).

  This component is responsible for:
  1. Listing all user projects, most recently updated first
  2. Opening a project in its workspace
  3. Deleting existing projects
  4. Sending people to the create-an-app page (CreateProject.vue)

  Design: the Frame look (.frame-page, shared/styles/frame.css, with this
  page's pieces in styles/frame-projects.css). The page's headline, a line
  under it and the ink Create new app button open the page; the projects
  follow as numbered rows in one panel. Creating an app has its own page.

  This is step 2 of 3 (Connect your AI, Projects, Workspace). While the
  server says no AI account is connected, a quiet note at the top points back
  to step 1. It never blocks the page.
-->
<template>
  <div class="spotlight frame-page projects-page">
    <!-- Confirm Modal (uses Teleport to body) -->
    <ConfirmModal
      :is-open="confirmModal.isModalOpen.value"
      :options="confirmModal.modalOptions.value"
      @confirm="confirmModal.handleConfirm"
      @cancel="confirmModal.handleCancel"
    />

    <DefaultLayout>
      <div class="editorial relative min-h-screen">
        <div class="relative">

          <!-- Signed out: the page's own opening statement -->
          <section v-if="showAuthError" :class="OPENER">
            <div class="sl-wrap flex flex-col items-start gap-[14px]">
              <p class="rise-item sl-eyebrow">Your apps</p>
              <h1 class="rise-item sl-display sl-h1" style="animation-delay: 60ms">
                Projects
              </h1>
              <p class="rise-item sl-lede" style="animation-delay: 120ms">
                Start a new project here, or open one you already have and keep building it in
                its workspace.
              </p>
            </div>
          </section>

          <!-- Signed out -->
          <section v-if="showAuthError" class="relative pb-20 md:pb-28">
            <div class="sl-wrap">
              <div class="rise-item pm-panel pm-signin" style="animation-delay: 90ms">
                <p class="pm-panel__title">Signed out</p>
                <h2 class="pm-signin__title">Sign in to see your projects</h2>
                <p class="pm-signin__text">
                  Your projects are tied to your account. Sign in to open them, or to start a new one.
                </p>
                <router-link to="/auth/signin" class="pm-btn group mt-5 focus-ring">
                  <span>Sign in</span>
                  <svg class="w-4 h-4 transition-transform duration-300 group-hover:translate-x-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 8l4 4m0 0l-4 4m4-4H3" />
                  </svg>
                </router-link>
              </div>
            </div>
          </section>

          <template v-else>
            <!-- Step 1 still open: a quiet way back to Connect your AI -->
            <div v-if="noAiAccount" class="sl-wrap pt-6">
              <div class="ai-nudge pm-panel pm-nudge" role="note">
                <p class="m-0 text-[14px] leading-[1.5] text-[color:var(--fm-panel-text)]">
                  Connect ChatGPT so Imagi can build with your own plan.
                </p>
                <router-link
                  id="projects-connect-ai"
                  :to="{ name: 'ai-setup' }"
                  class="pm-btn pm-btn--sm focus-ring"
                >Connect an account</router-link>
              </div>
            </div>

            <!-- The page's opening: its name, and the way to start a new app -->
            <section :class="OPENER">
              <div class="sl-wrap flex flex-wrap items-end justify-between gap-x-10 gap-y-6">
                <div class="flex flex-col items-start gap-[14px]">
                  <h1 class="rise-item sl-display sl-h1">Projects</h1>
                  <p class="rise-item sl-lede" style="animation-delay: 60ms">
                    Open an app to keep building it, or start a new one.
                  </p>
                </div>
                <div class="rise-item flex flex-col items-start gap-2" style="animation-delay: 120ms">
                  <p
                    v-if="atProjectLimit"
                    class="create-note--limit max-w-[34ch] text-[14px] leading-[1.5] text-sl-muted"
                  >
                    You're at your plan's project limit. Delete a project to make room for a new one.
                  </p>
                  <router-link
                    v-else
                    id="create-new-app"
                    :to="{ name: 'project-create' }"
                    class="pm-btn group focus-ring"
                  >
                    <span>Create new app</span>
                    <svg class="w-4 h-4 transition-transform duration-300 group-hover:translate-x-1 motion-reduce:transition-none" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
                      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 8l4 4m0 0l-4 4m4-4H3" />
                    </svg>
                  </router-link>
                </div>
              </div>
            </section>

            <!-- Your projects -->
            <section class="relative pb-[clamp(80px,10vw,128px)]">
              <div class="sl-wrap">
                <div
                  class="rise-item flex flex-wrap items-center justify-between gap-x-8 gap-y-[1.1rem] pb-5"
                  style="animation-delay: 160ms"
                >
                  <h2 class="m-0 whitespace-nowrap font-sl-display text-[19px] font-semibold tracking-[-0.01em] text-sl-text">
                    Your apps<template v-if="!isLoading && !error && displayedProjects.length > 0">
                      <span class="ml-2 font-sl-body text-[15px] font-normal tracking-[0] text-sl-muted">{{ searchQuery ? `${displayedProjects.length} found` : `${projects?.length || 0}` }}</span>
                    </template>
                  </h2>

                  <!-- Search. Nothing to search until there is something in the
                       list, and an empty field over an empty list is just a
                       second line saying nothing. -->
                  <div v-if="projects?.length" class="relative w-full max-w-[17rem] max-[560px]:max-w-none">
                    <svg class="pointer-events-none absolute left-[0.9rem] top-1/2 h-[15px] w-[15px] -translate-y-1/2 text-sl-faint" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                      <circle cx="11" cy="11" r="7" />
                      <path d="m20 20-3.5-3.5" />
                    </svg>
                    <label class="sr-only" for="project-search">Search projects</label>
                    <input
                      id="project-search"
                      v-model="searchQuery"
                      type="search"
                      class="h-9 w-full appearance-none rounded-[999px] border border-sl-line-strong bg-[color:var(--fm-panel)] pl-[2.3rem] pr-4 text-[14px] text-sl-text
                        [transition:border-color_0.18s_ease,box-shadow_0.18s_ease] placeholder:text-sl-placeholder hover:border-sl-muted
                        focus:border-sl-text focus:shadow-[0_0_0_4px_color-mix(in_srgb,var(--sl-text)_7%,transparent)] focus:![outline:none] [&::-webkit-search-cancel-button]:appearance-none"
                      placeholder="Search projects"
                    >
                  </div>
                </div>

                <!--
                  Deletion result, anchored in the library rather than a
                  bottom-right toast, so the confirmation reads as part of the
                  list the project was removed from.
                -->
                <Transition
                  enter-active-class="transition-all duration-300 ease-out"
                  enter-from-class="opacity-0 -translate-y-1"
                  enter-to-class="opacity-100 translate-y-0"
                  leave-active-class="transition-all duration-200 ease-in"
                  leave-from-class="opacity-100 translate-y-0"
                  leave-to-class="opacity-0 -translate-y-1"
                >
                  <div
                    v-if="deleteBanner"
                    :key="deleteBanner.id"
                    role="status"
                    aria-live="polite"
                    class="mb-4 flex items-start gap-3 rounded-[10px] px-4 py-3 text-[14px] leading-[1.5] text-sl-text"
                    :class="deleteBanner.type === 'error' ? 'bg-[color:color-mix(in_srgb,var(--sl-bad)_11%,transparent)]' : 'bg-[color:var(--fm-panel-tint)]'"
                  >
                    <span class="flex-1">{{ deleteBanner.message }}</span>
                    <button
                      type="button"
                      class="mt-[0.1rem] flex-none rounded-sm text-sl-muted [transition:color_0.18s_ease] hover:text-sl-text focus-ring"
                      aria-label="Dismiss notification"
                      @click="dismissDeleteBanner"
                    >
                      <svg class="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" aria-hidden="true">
                        <path d="M18 6 6 18M6 6l12 12" />
                      </svg>
                    </button>
                  </div>
                </Transition>

                <!-- Loading -->
                <p v-if="isLoading" class="flex" :class="STATE">
                  <span class="spinner h-4 w-4 flex-none rounded-[999px] border-[1.5px] border-current border-t-transparent text-sl-muted opacity-100" aria-hidden="true"></span>
                  <span>Loading your projects&hellip;</span>
                </p>

                <!-- Error -->
                <div v-else-if="error" class="block" :class="STATE">
                  <p :class="STATE_MESSAGE">{{ error }}</p>
                  <button type="button" class="pm-btn pm-btn--sm pm-btn--quiet mt-4 focus-ring" @click="retryFetch">Try again</button>
                </div>

                <!-- No search results -->
                <div v-else-if="searchQuery?.trim() && displayedProjects.length === 0 && projects.length > 0" class="block" :class="STATE">
                  <p :class="STATE_MESSAGE">No project matches &ldquo;{{ searchQuery }}&rdquo;.</p>
                </div>

                <!--
                  Empty state, keyed off what's actually shown rather than the
                  raw store list, so deleting the last project surfaces this
                  immediately instead of leaving an empty section.
                -->
                <div v-else-if="!displayedProjects.length" class="block" :class="STATE">
                  <p :class="STATE_MESSAGE">
                    No apps yet. Create your first one and Imagi builds the first version of it.
                  </p>
                  <router-link
                    v-if="!atProjectLimit"
                    id="create-first-app"
                    :to="{ name: 'project-create' }"
                    class="pm-btn pm-btn--sm mt-4 focus-ring"
                  >Create new app</router-link>
                </div>

                <!-- The list -->
                <!-- One panel of numbered rows split by hairlines (ProjectCard), most
                     recently updated first. -->
                <ol v-else class="project-list pm-panel pm-list m-0 list-none">
                  <li v-for="(project, i) in displayedProjects" :key="project.id">
                    <ProjectCard :project="project" :index="i + 1" @delete="confirmDelete" />
                  </li>
                </ol>
              </div>
            </section>
          </template>
        </div>
      </div>
    </DefaultLayout>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onBeforeUnmount, onMounted, onActivated } from 'vue'
import { useRouter } from 'vue-router'
import { DefaultLayout } from '@/shared/layouts'
import { useProjectStore } from '@/apps/imagi/build/stores/projectStore'
import { useNotification } from '@/shared/composables/useNotification'
import { ProjectCard } from '../components/molecules/cards'
import { useAuthStore } from '@/shared/stores/auth'
import { useConfirm } from '@/apps/imagi/build/composables/useConfirm'
import { useNotificationStore } from '@/shared/stores/notificationStore'
import { useProjectSearch } from '../composables/useProjectSearch'
import type { Project } from '@/apps/imagi/build/types/components'
import { normalizeProject } from '@/apps/imagi/build/types/components'
import { projectSlug } from '@/apps/imagi/build/utils/slug'
import { ConfirmModal } from '@/apps/imagi/build/components/organisms/modals'
import { peekPendingIdea } from '@/apps/home/utils/pendingIdea'
import { useUsageStore } from '@/shared/stores/usage'
import { useAIAccountsStore } from '@/apps/imagi/build/stores/aiAccountsStore'
import '../styles/frame-projects.css'


const router = useRouter()
const projectStore = useProjectStore()
const authStore = useAuthStore()
const { showNotification } = useNotification()
const confirmModal = useConfirm()
const { confirm } = confirmModal

// The plan's project limit (Free has none today). Once the projects list has
// loaded and the plan is full, the Create new app button gives way to a note.
// The server still enforces the limit.
const usageStore = useUsageStore()
// Step 1 of the flow. Only a definite "none connected" from the server shows
// the note; unknown (null) shows nothing.
const aiAccounts = useAIAccountsStore()
const noAiAccount = computed(() => Array.isArray(aiAccounts.connected) && aiAccounts.connected.length === 0)
const atProjectLimit = computed(() =>
  Array.isArray(projectStore.projects) &&
  !usageStore.canCreateProject(projectStore.projects.length)
)

// Shared class lists.
const OPENER = 'sl-opener !pb-[clamp(36px,5vw,56px)]'
const STATE = 'pm-panel pm-state items-center gap-[0.7rem] text-[14px] text-sl-muted'
const STATE_MESSAGE = 'm-0 text-pretty text-[14px] leading-[1.6] text-[color:var(--fm-panel-muted)]'

const isInitializing = ref(true)

// Deletion outcomes surface as an inline notice anchored in the project list
// (see template) rather than a bottom-right toast, so the confirmation reads as
// part of the list the project was removed from.
type DeleteBanner = { type: 'success' | 'error'; message: string; id: number }
const deleteBanner = ref<DeleteBanner | null>(null)
let deleteBannerTimer: ReturnType<typeof setTimeout> | null = null

const showDeleteBanner = (type: DeleteBanner['type'], message: string) => {
  if (deleteBannerTimer) clearTimeout(deleteBannerTimer)
  deleteBanner.value = { type, message, id: Date.now() }
  // Success auto-dismisses; errors stay until dismissed so they aren't missed.
  deleteBannerTimer = type === 'success'
    ? setTimeout(() => { deleteBanner.value = null; deleteBannerTimer = null }, 5000)
    : null
}

const dismissDeleteBanner = () => {
  if (deleteBannerTimer) { clearTimeout(deleteBannerTimer); deleteBannerTimer = null }
  deleteBanner.value = null
}

// Computed
const projects = computed(() => projectStore.projects)
const normalizedProjects = computed<Project[]>(() => {
  if (!projects.value) return [];
  return projects.value.map(project => {
    return normalizeProject(project);
  });
})
const isLoading = computed(() => projectStore.loading || isInitializing.value)
const error = computed(() => projectStore.error || '')
const showAuthError = computed(() => !authStore.isAuthenticated && !isLoading.value)

// Use project search composable
const { searchQuery, filteredProjects } = useProjectSearch(normalizedProjects, { includeDescription: true });

// Compute displayed projects
const displayedProjects = computed<Project[]>(() => {
  const hasSearchQuery = searchQuery.value?.trim().length > 0;

  if (hasSearchQuery) {
    return (filteredProjects.value || []).filter(project => project && project.id);
  }

  if (!normalizedProjects.value?.length) {
    return [];
  }

  return [...normalizedProjects.value]
    .filter(project => project && project.id)
    .sort((a, b) => {
      if (!a.updated_at) return 1;
      if (!b.updated_at) return -1;

      const dateA = new Date(a.updated_at).getTime()
      const dateB = new Date(b.updated_at).getTime()
      return dateB - dateA
    });
});

/**
 * Load/reload the projects list
 * This is the ONLY place that should handle loading the list of all projects
 */
const fetchProjects = async (force = false) => {
  if (!authStore.isAuthenticated) {
    isInitializing.value = false
    return
  }

  try {
    // First, ensure project store auth state is synchronized
    if (projectStore.isAuthenticated !== authStore.isAuthenticated) {
      projectStore.setAuthenticated(authStore.isAuthenticated)
    }

    await projectStore.fetchProjects(force)

  } catch (error: any) {
    console.error('Error fetching projects:', error)
    showNotification({
      message: error?.message || 'Failed to load projects',
      type: 'error'
    })
  } finally {
    isInitializing.value = false
  }
}

/**
 * Retry fetching projects if there was an error
 */
const retryFetch = () => {
  projectStore.clearError()
  fetchProjects(true) // Force refresh when retrying
}

/**
 * Confirm and delete a project
 * This is the ONLY place in the application that should call projectStore.deleteProject
 */
const confirmDelete = async (project: Project) => {
  if (!authStore.isAuthenticated) {
    showNotification({
      message: 'Please log in to delete projects',
      type: 'error'
    })
    return
  }

  // Use confirm dialog
  const confirmed = await confirm({
    title: 'Delete Project',
    message: `Are you sure you want to delete "${project.name}"? This action cannot be undone.`,
    confirmText: 'Delete',
    cancelText: 'Cancel',
    type: 'danger'
  })

  if (!confirmed) {
    return
  }

  // Capture the project name before deletion to ensure we have it for the notification
  const projectName = project.name || `Project ${project.id}` || 'Unknown Project'

  // Check if user is currently in the workspace for this project
  const isCurrentlyInWorkspace = router.currentRoute.value.name === 'builder-workspace' &&
                                 router.currentRoute.value.params.projectName === projectSlug(project)

  try {
    // The store owns the delete: it optimistically removes the project from the
    // list, records the deletion tombstone, clears the cache, and treats a 404
    // from the server as success. Because the list updates optimistically, the
    // UI reflects the deletion the moment this resolves — the remaining projects
    // (or the "No projects yet" empty state) render immediately without waiting
    // on a forced refetch that could hang or race and leave the panel spinning.
    await projectStore.deleteProject(String(project.id))

    // Confirm the deletion right away, independent of any background refresh.
    showDeleteBanner('success', `"${projectName}" deleted successfully`)

    // If the user was in the workspace for this project, navigate away from it.
    if (isCurrentlyInWorkspace) {
      await router.push({ name: 'projects' })
    }
  } catch (error: any) {
    console.error('Error deleting project:', error)

    // A real failure (the store already treats 404 as success). The optimistic
    // removal leaves the project missing from the list, so reconcile with the
    // server to bring it back, then report the error.
    showDeleteBanner('error', error?.message || `Failed to delete "${projectName}"`)

    try {
      await fetchProjects(true)
    } catch (refreshError) {
      console.warn('Failed to refresh projects after failed deletion:', refreshError)
    }
  }
}

// Set up watchers and lifecycle hooks
onMounted(async () => {
  console.debug('Projects mounted')

  // An idea typed into the home page's prompt belongs on the create page
  // (sign-in and Connect your AI can land here on the way).
  if (authStore.isAuthenticated && peekPendingIdea()) {
    router.replace({ name: 'project-create' })
    return
  }
  if (authStore.isAuthenticated) {
    void usageStore.fetchUsage()
    void aiAccounts.fetchConnected(true)
  }

  // Always force refresh projects when the dashboard loads to ensure we have the latest data
  try {
    console.debug('Forcing refresh of projects on dashboard load')
    // Force refresh to always get the latest projects from API
    await fetchProjects(true)
  } catch (error) {
    console.error('Initial project fetch failed:', error)

    // Wait a moment and try again if authentication is confirmed
    if (authStore.isAuthenticated) {
      setTimeout(async () => {
        try {
          console.debug('Retrying project fetch after initial failure')
          await fetchProjects(true) // Force on retry after failure
        } catch (retryError) {
          console.error('Retry fetch also failed:', retryError)
        }
      }, 2000)
    }
  }
})

// Add support for keep-alive to refresh when component is re-activated
onActivated(async () => {
  console.debug('Projects activated - refreshing projects from API')
  if (authStore.isAuthenticated) {
    // Always force refresh projects when the component is activated (tab switch, navigation back, etc.)
    try {
      await fetchProjects(true) // Always force refresh to get latest state from API
    } catch (error) {
      console.error('Failed to refresh projects on activation:', error)
    }
  }
})

// Clean up resources when leaving the dashboard
onBeforeUnmount(() => {
  // Clear dashboard-specific notifications when leaving
  const notificationStore = useNotificationStore()
  notificationStore.clear()
  // Drop any pending deletion-banner auto-dismiss timer.
  if (deleteBannerTimer) clearTimeout(deleteBannerTimer)
})
</script>

<style scoped>
/* The spinner's turn. Keyframes stay CSS: scoped keyframe names are hashed,
   so a utility can't reference them. */
.spinner {
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .spinner {
    animation: none;
  }
}
</style>
