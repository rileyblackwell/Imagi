import { describe, it, expect, beforeEach, vi } from 'vitest'
import { aiSetupKey, aiSetupRedirect, isAiSetupDone, markAiSetupDone, resolveAiSetupRedirect } from '../aiSetup'

const ada = { id: 7, username: 'ada' }
const signedIn = { isAuthenticated: true, user: ada }

describe('the AI accounts setup screen guard', () => {
  beforeEach(() => localStorage.clear())

  it('keys the choice to the person, by id first', () => {
    expect(aiSetupKey(ada)).toBe('imagi:ai-setup-done:7')
    expect(aiSetupKey({ username: 'bo' })).toBe('imagi:ai-setup-done:bo')
  })

  it('sends a signed-in person to the setup screen on the way into the product, the first time', () => {
    expect(aiSetupRedirect({ name: 'projects' }, signedIn)).toEqual({ name: 'ai-setup' })
    expect(aiSetupRedirect({ name: 'builder' }, signedIn)).toEqual({ name: 'ai-setup' })
  })

  it('lets them through once they have continued past it', () => {
    markAiSetupDone(ada)
    expect(isAiSetupDone(ada)).toBe(true)
    expect(aiSetupRedirect({ name: 'projects' }, signedIn)).toBeNull()
  })

  it('remembers each person separately', () => {
    markAiSetupDone(ada)
    expect(aiSetupRedirect({ name: 'projects' }, { isAuthenticated: true, user: { id: 8, username: 'bo' } }))
      .toEqual({ name: 'ai-setup' })
  })

  it('leaves other pages, and visitors, alone', () => {
    for (const name of ['builder-workspace', 'settings', 'ai-setup', 'home']) {
      expect(aiSetupRedirect({ name }, signedIn)).toBeNull()
    }
    expect(aiSetupRedirect({ name: 'projects' }, { isAuthenticated: false, user: null })).toBeNull()
  })
})

describe('skipping the setup screen for people who already connected an AI account', () => {
  beforeEach(() => localStorage.clear())

  it('lets someone with a connected account straight through, and remembers it', async () => {
    const lookup = vi.fn().mockResolvedValue(true)
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toBeNull()
    expect(isAiSetupDone(ada)).toBe(true)
  })

  it('still shows the screen when no account is connected', async () => {
    const lookup = vi.fn().mockResolvedValue(false)
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toEqual({ name: 'ai-setup' })
    expect(isAiSetupDone(ada)).toBe(false)
  })

  it('shows the screen when the server can not say', async () => {
    const lookup = vi.fn().mockRejectedValue(new Error('offline'))
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toEqual({ name: 'ai-setup' })
  })

  it('does not ask the server once the screen is done, or on other pages', async () => {
    const lookup = vi.fn().mockResolvedValue(true)
    expect(await resolveAiSetupRedirect({ name: 'settings' }, signedIn, lookup)).toBeNull()
    markAiSetupDone(ada)
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toBeNull()
    expect(lookup).not.toHaveBeenCalled()
  })
})
