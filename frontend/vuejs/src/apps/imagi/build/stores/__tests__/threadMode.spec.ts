import { describe, it, expect } from 'vitest'
import { threadMode, THREAD_MODE_LABEL } from '../agentStore'
import type { AgentInstance } from '../../types/services'

const thread = (over: Partial<AgentInstance>) =>
  ({ kind: 'task', isProcessing: false, archivedAt: null, reviewStatus: 'active', schedule: null, ...over }) as AgentInstance

describe('threadMode', () => {
  it('has three states and only three', () => {
    expect(Object.values(THREAD_MODE_LABEL)).toEqual(['Working', 'Waiting', 'Finished'])
  })

  it('counts a live run, a thread about to start and a lined-up thread as working', () => {
    expect(threadMode(thread({ isProcessing: true, reviewStatus: 'accepted' }))).toBe('working')
    expect(threadMode(thread({ reviewStatus: 'active' }))).toBe('working')
    expect(threadMode(thread({ schedule: { status: 'waiting', waits_on: [] } as any }))).toBe('working')
  })

  it('counts a question, a pick, a stopped run and a hold as waiting', () => {
    for (const reviewStatus of ['input', 'ready', 'failed'] as const) {
      expect(threadMode(thread({ reviewStatus }))).toBe('waiting')
    }
    expect(threadMode(thread({ schedule: { status: 'blocked', waits_on: [] } as any }))).toBe('waiting')
  })

  it('counts work that is in, discarded or archived as finished', () => {
    expect(threadMode(thread({ reviewStatus: 'accepted' }))).toBe('finished')
    expect(threadMode(thread({ reviewStatus: 'dismissed' }))).toBe('finished')
    expect(threadMode(thread({ reviewStatus: 'input', archivedAt: '2026-12-01T00:00:00Z' }))).toBe('finished')
  })
})
