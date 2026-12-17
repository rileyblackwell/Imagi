/**
 * Reading the project memory for the memory view.
 *
 * The memory is a short summary and titled memories in a few fixed folders
 * (services/project_memory.py on the backend). Every write is a change with
 * a byline and Undo; these helpers say who made it and what it did, in a
 * few plain words.
 */
import type { ProjectMemory, ProjectMemoryChange, ProjectMemoryLine } from '../types/services'

/** How many memories the project holds. */
export function memoryCount(memory: ProjectMemory | null | undefined): number {
  return (memory?.folders ?? []).reduce((n, f) => n + f.entries.length, 0)
}

/** Who made a change, in a few words. */
export function changeByline(change: ProjectMemoryChange): string {
  const title = change.source?.title
  switch (change.author) {
    case 'user':
      return 'You'
    case 'thread':
      return title ? `Thread · ${title}` : 'A thread'
    case 'coordinator':
      return 'Coordinator'
    case 'tidy':
      return 'Daily tidy-up'
    default:
      if (change.source?.kind === 'task') return title ? `Saved from thread · ${title}` : 'Saved from a thread'
      return 'Saved from your chat'
  }
}

export interface ChangeLineView {
  /** + added, ~ changed, − removed */
  mark: '+' | '~' | '−'
  text: string
  /** Shown struck through: what went */
  gone: boolean
}

/** One thing a change did, as the view shows it. */
export function describeLine(line: ProjectMemoryLine): ChangeLineView {
  switch (line.op) {
    case 'add':
      return { mark: '+', text: line.title || line.text, gone: false }
    case 'remove':
      return { mark: '−', text: line.title || line.text, gone: true }
    case 'summary':
      return { mark: '~', text: line.text ? 'Rewrote the summary' : 'Cleared the summary', gone: false }
    default: {
      const before = typeof line.before === 'object' ? line.before : undefined
      const title = line.title || line.text
      if (before && before.title !== title) return { mark: '~', text: `${before.title} → ${title}`, gone: false }
      if (before && before.kept !== line.kept && before.body === line.body) {
        return { mark: '~', text: line.kept ? `Kept ${title}` : `Stopped keeping ${title}`, gone: false }
      }
      return { mark: '~', text: title, gone: false }
    }
  }
}

/**
 * Memories saved or changed on their own since the user last looked
 * (`seen`, the version they had seen), by path. A first look marks nothing.
 */
export function freshPaths(memory: ProjectMemory | null | undefined, seen: number): Set<string> {
  if (!memory || !seen || seen >= memory.version) return new Set()
  // Each write bumps the version once, so the newest (version - seen)
  // changes are the ones saved since.
  return new Set(
    memory.changes
      .slice(0, memory.version - seen)
      .filter(c => !c.undone && c.author !== 'user')
      .flatMap(c => c.lines)
      .filter(l => (l.op === 'add' || l.op === 'update') && l.path)
      .map(l => l.path as string),
  )
}

/** "just now", "5 min ago", "3 h ago", then a date. */
export function timeAgo(iso: string | null | undefined, now: number = Date.now()): string {
  if (!iso) return ''
  const then = new Date(iso).getTime()
  if (Number.isNaN(then)) return ''
  const minutes = Math.floor((now - then) / 60000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} h ago`
  return new Date(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
}
