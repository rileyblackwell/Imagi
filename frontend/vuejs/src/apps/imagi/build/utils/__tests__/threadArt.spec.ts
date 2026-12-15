import { describe, it, expect } from 'vitest'
import { threadArt, threadArtClass, THREAD_ARTS } from '../threadArt'

describe('threadArt', () => {
  it('gives a thread the same colour every time', () => {
    expect(threadArt(42)).toBe(threadArt(42))
    expect(threadArt('inst-7')).toBe(threadArt('inst-7'))
  })

  it('walks through all four colours for neighbouring threads', () => {
    expect([0, 1, 2, 3].map(threadArt)).toEqual([...THREAD_ARTS])
    expect(threadArt(4)).toBe(threadArt(0))
  })

  it('always answers with a colour, even with no id', () => {
    expect(threadArt(null)).toBe('dawn')
    expect(threadArt(undefined)).toBe('dawn')
    expect(THREAD_ARTS).toContain(threadArt('a string id'))
    expect(THREAD_ARTS).toContain(threadArt(-3))
  })

  it('names the classes that paint it', () => {
    expect(threadArtClass(1)).toBe('iw-art iw-art--sky')
  })
})
