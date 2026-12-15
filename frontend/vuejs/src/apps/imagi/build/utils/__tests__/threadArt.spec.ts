import { describe, it, expect } from 'vitest'
import { threadArt, threadArtSeed, THREAD_ARTS } from '../threadArt'

describe('threadArt', () => {
  it('gives the same thread the same colour every time', () => {
    for (const seed of [1, 42, 9001, 'abc', 'task-7']) {
      expect(threadArt(seed)).toBe(threadArt(seed))
    }
  })

  it('only ever picks one of the Frame paintings', () => {
    for (let id = 0; id < 200; id++) expect(THREAD_ARTS).toContain(threadArt(id))
  })

  it('spreads threads across all four paintings', () => {
    const seen = new Set(Array.from({ length: 40 }, (_, id) => threadArt(id)))
    expect(seen.size).toBe(THREAD_ARTS.length)
  })

  it('falls back to the first painting with no seed', () => {
    expect(threadArt(null)).toBe('dawn')
    expect(threadArt(undefined)).toBe('dawn')
    expect(threadArt('')).toBe('dawn')
  })

  it('keys a thread on its conversation, the id its check-ins carry', () => {
    expect(threadArtSeed({ conversationId: 12, id: 'x' })).toBe(12)
    expect(threadArtSeed({ conversationId: null, id: 'x' })).toBe('x')
    // A number and its string form paint the same, so either id works.
    expect(threadArt(12)).toBe(threadArt('12'))
  })
})
