import { computed, onBeforeUnmount, watch, type Ref } from 'vue'
import { useAuthStore } from '@/shared/stores/auth'
import { useProjectStore } from '@/apps/imagi/build/stores/projectStore'
import { followPicture, forgetPictures, keepPicturesOf, restorePictures, setInWorkspace } from './appPictures'
import { FIRST_SHOWN, MORE_SHOWN, mostRecentFirst } from './projectOrder'

/**
 * Have the projects page ready before it is opened: from sign-in, or from the
 * first page of a signed-in visit, load the list and the pictures of the apps
 * it shows first, then of the ones behind Load more. An app that is edited
 * moves up the list, and its picture is asked for again.
 *
 * The server takes the ones that are missing or out of date as it is asked.
 * Call once, from App.vue.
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
    await Promise.allSettled(ids.slice(0, FIRST_SHOWN).map(id => followPicture(id)))
    if (!auth.isAuthenticated) return
    await Promise.allSettled(ids.slice(FIRST_SHOWN).map(id => followPicture(id)))
  }, { immediate: true })
}

/** Back out of an app's workspace: if the app is new or has changed, have its
 * picture taken and fetched, so the projects page shows it as it was left. */
export function usePictureOnLeaving(projectId: Ref<string>): void {
  watch(projectId, setInWorkspace, { immediate: true })
  onBeforeUnmount(() => {
    setInWorkspace('')
    if (projectId.value) void followPicture(projectId.value)
  })
}
