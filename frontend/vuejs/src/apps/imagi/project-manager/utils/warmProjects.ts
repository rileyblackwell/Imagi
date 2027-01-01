import { computed, onBeforeUnmount, onMounted, watch, type Ref } from 'vue'
import { useAuthStore } from '@/shared/stores/auth'
import { useProjectStore } from '@/apps/imagi/build/stores/projectStore'
import { forgetPictures, keepPicturesOf, refreshPicture, restorePictures } from './appPictures'
import { FIRST_SHOWN, MORE_SHOWN, mostRecentFirst } from './projectOrder'

/**
 * Have the projects page ready before it is opened: from sign-in, or from the
 * first page of a signed-in visit, load the list and the pictures of the apps
 * it shows first, then of the ones behind Load more. An app that is edited
 * moves up the list, and its picture is asked for again.
 *
 * Only reads what the server has. Call once, from App.vue.
 */
export function warmProjects(): void {
  const auth = useAuthStore()
  const store = useProjectStore()

  watch(() => auth.isAuthenticated, (signedIn) => {
    if (!signedIn) return forgetPictures()
    restorePictures()
    // After the project store's own watcher has seen the sign-in
    void Promise.resolve().then(() => store.fetchProjects()).catch(() => {})
  }, { immediate: true, flush: 'post' })

  const recent = computed(() => mostRecentFirst(store.projects).slice(0, FIRST_SHOWN + MORE_SHOWN))
  watch(() => recent.value.map(project => `${project.id} ${project.updated_at}`).join(), async () => {
    const ids = recent.value.map(project => String(project.id))
    if (!ids.length) return
    void keepPicturesOf(store.projects.map(project => String(project.id)))
    await Promise.allSettled(ids.slice(0, FIRST_SHOWN).map(refreshPicture))
    if (!auth.isAuthenticated) return
    await Promise.allSettled(ids.slice(FIRST_SHOWN).map(refreshPicture))
  }, { immediate: true })
}

const BEING_TAKEN_MS = 5000
const UP_TO_DATE_MS = 60_000

/** While an app is open in its workspace, keep its picture up to date here, so
 * going back to the projects page shows the app as it was left. */
export function useFreshPicture(projectId: Ref<string>): void {
  let timer: ReturnType<typeof setTimeout> | undefined
  let gone = false

  async function ask() {
    clearTimeout(timer)
    const id = projectId.value
    let updating = false
    if (id && !document.hidden) updating = await refreshPicture(id).catch(() => false)
    if (gone || id !== projectId.value) return
    clearTimeout(timer)
    timer = setTimeout(ask, updating ? BEING_TAKEN_MS : UP_TO_DATE_MS)
  }

  onMounted(ask)
  watch(projectId, ask)
  onBeforeUnmount(() => {
    gone = true
    clearTimeout(timer)
  })
}
