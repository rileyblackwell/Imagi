import { computed, ref } from 'vue'
import { AppErrorService, type AppErrorDto } from '../services/appErrorService'

/** The agent an error went to, for the workspace to show it working. */
export type ErrorRouting = { to: 'thread' | 'coordinator'; conversation_id: number }

// A poll already on its way when a button was pressed answers with how things
// stood before; for this long it can't undo the press.
const STALE_POLL_MS = 5000

/**
 * The errors the running app reported, as the workspace shows them. Each
 * waits until the user presses Fix it or closes it: nothing is sent to an
 * agent from here on its own. The server holds what was decided (backend:
 * app_errors.py), so an error is asked about once, on any device.
 */
export function useAppErrors(projectId: () => string, onSent: (routing: ErrorRouting) => void) {
  const errors = ref<AppErrorDto[]>([])
  const busy = ref(false)
  const problem = ref('')
  const pressedAt = new Map<number, number>()
  const closed = new Set<number>()

  const waiting = computed(() => errors.value.filter((e) => e.state === 'waiting'))
  const fixing = computed(() => errors.value.filter((e) => e.state === 'fixing'))
  /** What the notice is about: errors that need an answer come first. */
  const shown = computed(() => (waiting.value.length ? waiting.value : fixing.value))

  function forget(gone: (e: AppErrorDto) => boolean) {
    if (errors.value.some(gone)) errors.value = errors.value.filter((e) => !gone(e))
    if (!waiting.value.length) problem.value = ''
  }

  /** Take in what the server says about these errors; others stay as they are. */
  function apply(list: AppErrorDto[] | undefined) {
    for (const error of list ?? []) {
      if (error.state === 'waiting' && Date.now() - (pressedAt.get(error.id) ?? 0) < STALE_POLL_MS) continue
      if (error.new && error.to && error.conversation_id) {
        onSent({ to: error.to, conversation_id: error.conversation_id })
      }
      if (error.state === 'waiting') closed.delete(error.id)
      if (error.state === 'done' || error.state === 'dismissed' || closed.has(error.id)) {
        forget((e) => e.id === error.id)
        continue
      }
      const at = errors.value.findIndex((e) => e.id === error.id)
      if (at < 0) errors.value.push(error)
      else errors.value[at] = error
    }
  }

  async function fix() {
    const ids = waiting.value.map((e) => e.id)
    if (busy.value || !ids.length) return
    const project = projectId()
    busy.value = true
    problem.value = ''
    try {
      const sent = await AppErrorService.fix(project, ids)
      if (projectId() !== project) return
      for (const id of ids) pressedAt.set(id, Date.now())
      apply(sent)
    } catch (e) {
      if (projectId() === project) problem.value = e instanceof Error ? e.message : "That didn't work. Try again."
    } finally {
      busy.value = false
    }
  }

  /** Close the notice. A waiting error is not asked about again; one being
   *  fixed only leaves the screen. */
  function dismiss() {
    const ids = waiting.value.map((e) => e.id)
    problem.value = ''
    if (!ids.length) {
      for (const e of fixing.value) closed.add(e.id)
      forget((e) => e.state === 'fixing')
      return
    }
    for (const id of ids) pressedAt.set(id, Date.now())
    forget((e) => ids.includes(e.id))
    AppErrorService.dismiss(projectId(), ids).catch(() => {
      // Not saved: it is asked about again the next time the app reports it.
    })
  }

  function clear() {
    errors.value = []
    problem.value = ''
    pressedAt.clear()
    closed.clear()
  }

  return {
    errors, waiting, fixing, shown, busy, problem,
    apply, fix, dismiss, clear,
    /** Drop waiting errors that no longer hold; one still there is reported again. */
    forgetWaiting: (gone: (e: AppErrorDto) => boolean) => forget((e) => e.state === 'waiting' && gone(e)),
  }
}
