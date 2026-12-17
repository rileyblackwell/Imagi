import { describe, it, expect, beforeEach, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useModelDefaultsStore } from '../modelDefaults'

const api = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn() }))
vi.mock('@/shared/services/api', () => ({ default: api }))

describe('model defaults store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    api.get.mockReset()
    api.put.mockReset()
    vi.spyOn(console, 'error').mockImplementation(() => {})
  })

  it('starts the coordinator on Opus 5.5 at Medium and threads on Luna, Extra High, Fast', () => {
    const store = useModelDefaultsStore()
    expect(store.defaults.coordinator).toEqual({ model: 'claude-opus-5-5', effort: 'medium', serviceTier: '' })
    expect(store.defaults.thread).toEqual({ model: 'gpt-6-luna', effort: 'xhigh', serviceTier: 'fast' })
  })

  it('loads the saved defaults once', async () => {
    api.get.mockResolvedValue({
      data: {
        coordinator: { model: 'claude-fable-5-2', effort: 'high', service_tier: '' },
        thread: { model: 'gpt-6-luna', effort: 'low', service_tier: 'fast' },
        saved: true,
      },
    })
    const store = useModelDefaultsStore()
    await store.load()
    await store.load()
    expect(api.get).toHaveBeenCalledTimes(1)
    expect(store.saved).toBe(true)
    expect(store.defaults.thread).toEqual({ model: 'gpt-6-luna', effort: 'low', serviceTier: 'fast' })
  })

  it('takes the server answer as saved, and says so plainly when saving fails', async () => {
    const store = useModelDefaultsStore()
    api.put.mockResolvedValueOnce({
      data: {
        coordinator: { model: 'gpt-6.2-sol', effort: 'xhigh', service_tier: '' },
        thread: { model: 'claude-opus-5-5', effort: 'medium', service_tier: '' },
        saved: true,
      },
    })
    const ok = await store.save({
      coordinator: { model: 'gpt-6.2-sol', effort: 'max', serviceTier: '' },
      thread: { model: 'claude-opus-5-5', effort: 'medium', serviceTier: '' },
    })
    expect(ok).toBe(true)
    expect(api.put.mock.calls[0]![1].coordinator).toEqual({ model: 'gpt-6.2-sol', effort: 'max', service_tier: '' })
    expect(store.defaults.coordinator.effort).toBe('xhigh')

    api.put.mockRejectedValueOnce(new Error('offline'))
    expect(await store.save(store.defaults)).toBe(false)
    expect(store.error).toContain("weren't saved")
  })
})
