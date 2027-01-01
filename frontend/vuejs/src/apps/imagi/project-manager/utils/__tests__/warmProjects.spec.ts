import { Blob as NodeBlob } from 'node:buffer'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { effectScope, reactive, ref, type EffectScope } from 'vue'
import { flushPromises, mount } from '@vue/test-utils'

const getProjectPicture = vi.fn()
vi.mock('@/apps/imagi/build/services/projectService', () => ({
  ProjectService: { getProjectPicture: (id: string, have?: string) => getProjectPicture(id, have) },
}))
const auth = reactive({ isAuthenticated: false })
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => auth }))
const store = reactive({ projects: [] as any[], fetchProjects: vi.fn() })
vi.mock('@/apps/imagi/build/stores/projectStore', () => ({ useProjectStore: () => store }))

/** A Cache Storage that outlives a reload of the page's modules. */
function fakeCaches() {
  const kept = new Map<string, Response>()
  const at = (r: any) => new URL(typeof r === 'string' ? r : r.url, 'http://localhost').href
  const one = {
    keys: async () => [...kept.keys()].map(url => ({ url })),
    match: async (r: any) => kept.get(at(r))?.clone(),
    put: async (r: any, response: Response) => void kept.set(at(r), response),
    delete: async (r: any) => kept.delete(at(r)),
  }
  return { kept, open: async () => one, delete: async () => kept.clear() }
}

const app = (id: number) => ({ id, updated_at: new Date(2027, 0, 40 - id).toISOString() })
// jsdom's own Blob can't go into a Response
const picture = { image: new NodeBlob(['jpeg']), version: 'v1', updating: false }

describe('having the projects page ready', () => {
  let scope: EffectScope
  let storage: ReturnType<typeof fakeCaches>

  // As App.vue does on each page load
  async function open() {
    vi.resetModules()
    const warm = await import('../warmProjects')
    const pictures = await import('../appPictures')
    scope = effectScope()
    scope.run(() => warm.warmProjects())
    await flushPromises()
    await flushPromises()
    return { ...warm, ...pictures }
  }

  beforeEach(() => {
    storage = fakeCaches()
    vi.stubGlobal('caches', storage)
    let made = 0
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: () => `blob:${++made}`, revokeObjectURL: vi.fn() }))
    auth.isAuthenticated = false
    store.projects = []
    store.fetchProjects.mockReset().mockImplementation(async () => { store.projects = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13].map(app) })
    getProjectPicture.mockReset().mockResolvedValue(picture)
  })
  afterEach(() => {
    scope.stop()
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('fetches nothing signed out, and the first two rounds of pictures at sign-in', async () => {
    const page = await open()
    expect(store.fetchProjects).not.toHaveBeenCalled()
    auth.isAuthenticated = true
    await flushPromises()
    await flushPromises()
    expect(getProjectPicture.mock.calls.map(call => call[0])).toEqual(['1', '2', '3', '4', '5', '6', '7', '8', '9', '10', '11'])
    expect(page.pictureUrl(3)).toMatch(/^blob:/)
  })

  it('starts the next visit with the pictures of the last, and asks only for changed ones', async () => {
    auth.isAuthenticated = true
    await open()
    scope.stop()
    store.projects = []
    getProjectPicture.mockReset().mockReturnValue(new Promise(() => {}))
    const page = await open()
    await vi.waitFor(() => expect(getProjectPicture).toHaveBeenCalledWith('1', 'v1'))
    expect(page.pictureUrl(1)).toMatch(/^blob:/)
  })

  it('asks again for an app that was edited', async () => {
    auth.isAuthenticated = true
    await open()
    getProjectPicture.mockClear()
    store.projects = store.projects.map(p => (p.id === 2 ? { ...p, updated_at: new Date(2027, 5, 1).toISOString() } : p))
    await flushPromises()
    expect(getProjectPicture).toHaveBeenCalledWith('2', 'v1')
  })

  it('forgets everything at sign-out, and what was still on its way', async () => {
    auth.isAuthenticated = true
    let answer: (p: typeof picture) => void = () => {}
    getProjectPicture.mockImplementation((id: string) => id === '4' ? new Promise(r => { answer = r }) : Promise.resolve(picture))
    const page = await open()
    auth.isAuthenticated = false
    await flushPromises()
    answer(picture)
    await flushPromises()
    expect([1, 2, 3, 4, 5].map(page.pictureUrl).join('')).toBe('')
    expect(storage.kept.size).toBe(0)
  })

  it('forgets a deleted app', async () => {
    auth.isAuthenticated = true
    const page = await open()
    store.projects = store.projects.filter(p => p.id !== 1)
    await flushPromises()
    expect(page.pictureUrl(1)).toBe('')
    expect([...storage.kept.keys()].some(url => url.endsWith('/1'))).toBe(false)
  })

  it('asks for the picture on leaving the workspace, not before, and waits for a new one', async () => {
    const page = await open()
    vi.useFakeTimers()
    getProjectPicture.mockReset().mockResolvedValueOnce({ image: null, version: '', updating: true }).mockResolvedValue(picture)
    const workspace = mount({ setup: () => page.usePictureOnLeaving(ref('30')), template: '<i/>' })
    void page.followPicture(30) // as the list does for an app just created
    await vi.advanceTimersByTimeAsync(600_000)
    expect(getProjectPicture).not.toHaveBeenCalled()
    workspace.unmount()
    await vi.advanceTimersByTimeAsync(5000)
    expect(page.pictureUrl(30)).toMatch(/^blob:/)
    await vi.advanceTimersByTimeAsync(600_000)
    expect(getProjectPicture).toHaveBeenCalledTimes(2)
  })
})
