import { describe, it, expect, beforeEach, vi } from 'vitest'
import { aiSetupSkipKey, aiSetupRedirect, isAiSetupSkipped, skipAiSetupForNow, resolveAiSetupRedirect } from '../aiSetup'

const ada = { id: 7, username: 'ada' }
const signedIn = { isAuthenticated: true, user: ada }

describe('the Connect your AI step guard', () => {
  beforeEach(() => {
    localStorage.clear()
    sessionStorage.clear()
  })

  it('keys a skip to the person, by id first', () => {
    expect(aiSetupSkipKey(ada)).toBe('imagi:ai-setup-skipped:7')
    expect(aiSetupSkipKey({ username: 'bo' })).toBe('imagi:ai-setup-skipped:bo')
  })

  it('points a signed-in person heading into the product at the screen', () => {
    expect(aiSetupRedirect({ name: 'projects' }, signedIn)).toEqual({ name: 'ai-setup' })
    expect(aiSetupRedirect({ name: 'builder' }, signedIn)).toEqual({ name: 'ai-setup' })
    expect(aiSetupRedirect({ name: 'project-create' }, signedIn)).toEqual({ name: 'ai-setup' })
  })

  it('lets them in for the rest of the visit once they skip, in this tab only', () => {
    skipAiSetupForNow(ada)
    expect(isAiSetupSkipped(ada)).toBe(true)
    expect(aiSetupRedirect({ name: 'projects' }, signedIn)).toBeNull()
    expect(localStorage.length).toBe(0)
  })

  it('remembers each person separately', () => {
    skipAiSetupForNow(ada)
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

describe('asking the server whether an AI account is connected', () => {
  beforeEach(() => sessionStorage.clear())

  it('lets someone with a connected account straight through', async () => {
    const lookup = vi.fn().mockResolvedValue(true)
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toBeNull()
    expect(lookup).toHaveBeenCalledOnce()
  })

  it('shows the screen every visit while nothing is connected', async () => {
    const lookup = vi.fn().mockResolvedValue(false)
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toEqual({ name: 'ai-setup' })
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toEqual({ name: 'ai-setup' })
  })

  it('brings the screen back after the last account is disconnected', async () => {
    const lookup = vi.fn().mockResolvedValueOnce(true).mockResolvedValueOnce(false)
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toBeNull()
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toEqual({ name: 'ai-setup' })
  })

  it('shows the screen when the server can not say', async () => {
    const lookup = vi.fn().mockRejectedValue(new Error('offline'))
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toEqual({ name: 'ai-setup' })
  })

  it('does not ask the server after a skip, or on other pages', async () => {
    const lookup = vi.fn().mockResolvedValue(true)
    expect(await resolveAiSetupRedirect({ name: 'settings' }, signedIn, lookup)).toBeNull()
    skipAiSetupForNow(ada)
    expect(await resolveAiSetupRedirect({ name: 'projects' }, signedIn, lookup)).toBeNull()
    expect(lookup).not.toHaveBeenCalled()
  })
})
