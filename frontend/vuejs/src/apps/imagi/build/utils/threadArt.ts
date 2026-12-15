/**
 * threadArt.ts — each thread's own colour, for the Desk design.
 *
 * Every thread gets one of Frame's four painted palettes (the homepage's
 * art frames), picked from a stable key so the same thread wears the same
 * colour everywhere: its tile in the Threads tab, its inbox row, its own
 * header, and its card in the coordinator. Key a thread by its backend
 * conversation id (a check-in's task.id is the same number); fall back to
 * the local id only before the thread has been saved.
 */
export const THREAD_ARTS = ['dawn', 'sky', 'peach', 'lilac'] as const
export type ThreadArt = (typeof THREAD_ARTS)[number]

export function threadArt(seed: string | number | null | undefined): ThreadArt {
  if (seed === null || seed === undefined || seed === '') return THREAD_ARTS[0]
  const text = String(seed)
  let hash = 0
  for (let i = 0; i < text.length; i++) {
    hash = (hash * 31 + text.charCodeAt(i)) >>> 0
  }
  return THREAD_ARTS[hash % THREAD_ARTS.length]!
}

/** The key a thread's colour is picked from. */
export function threadArtSeed(instance: { conversationId: number | null; id: string }): string | number {
  return instance.conversationId ?? instance.id
}
