/**
 * A thread's painted colour, the Desk design's way of telling threads apart.
 *
 * Each thread wears one of Frame's four painted gradients (the home page's
 * picture frames: dawn, sky, peach, lilac) everywhere it shows: its tile in
 * the coordinator's In progress tray, its mark in the chat and the questions
 * queue, and its row and header in the Threads tab. The colour comes from the
 * thread's conversation id, so it is the same on every screen and after a
 * reload without being stored anywhere.
 *
 * The gradients themselves are the `.iw-art--*` classes in
 * styles/workspace.css (light and dark).
 */
export type ThreadArt = 'dawn' | 'sky' | 'peach' | 'lilac'

export const THREAD_ARTS: readonly ThreadArt[] = ['dawn', 'sky', 'peach', 'lilac']

/** The painted colour for a thread, from its conversation id. A numeric id
 *  walks the four in order (so threads started one after another differ); any
 *  other id is hashed. No id yet (a dispatch still loading) is dawn. */
export function threadArt(id: number | string | null | undefined): ThreadArt {
  if (id === null || id === undefined || id === '') return 'dawn'
  let n: number
  if (typeof id === 'number' && Number.isFinite(id)) {
    n = Math.abs(Math.trunc(id))
  } else {
    n = 0
    for (const ch of String(id)) n = (Math.imul(n, 31) + ch.charCodeAt(0)) >>> 0
  }
  return THREAD_ARTS[n % THREAD_ARTS.length]!
}

/** The class pair for an element that wears a thread's colour. */
export function threadArtClass(id: number | string | null | undefined): string {
  return `iw-art iw-art--${threadArt(id)}`
}
