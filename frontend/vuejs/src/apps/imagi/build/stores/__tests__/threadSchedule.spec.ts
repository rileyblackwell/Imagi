import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import type { AgentInstance, ProjectMemory, ProjectMemoryChange, ThreadScheduleDto } from '../../types/services'

// Mock the services the store talks to (no network in unit tests).
const agentService = vi.hoisted(() => ({
  getConversation: vi.fn(),
  listCheckIns: vi.fn(),
  getMemory: vi.fn(),
  addMemoryEntry: vi.fn(),
  editMemoryEntry: vi.fn(),
  deleteMemoryEntry: vi.fn(),
  saveMemorySummary: vi.fn(),
  undoMemoryChange: vi.fn(),
}))
vi.mock('../../services/agentService', () => ({ AgentService: agentService }))
vi.mock('../../services/fileService', () => ({ FileService: { getProjectFiles: vi.fn() } }))

import { useAgentStore, isHeldThread } from '@/apps/imagi/build/stores/agentStore'
import { heldStatus, scheduleLine } from '@/apps/imagi/build/utils/threadSchedule'
import { changeByline, describeLine, freshPaths, memoryCount } from '@/apps/imagi/build/utils/projectMemory'

const settle = () => new Promise(resolve => setTimeout(resolve, 0))

let nextId = 100

function thread(overrides: Partial<AgentInstance> = {}): AgentInstance {
  return {
    id: `inst-${nextId++}`,
    conversationId: nextId,
    title: '',
    kind: 'task',
    parentId: 1,
    reviewStatus: 'active',
    variantGroup: '',
    hasWorktree: false,
    totalTokens: null,
    selectedModelId: 'claude-opus-5-6',
    selectedEffort: 'medium',
    selectedFile: null,
    conversation: [],
    isProcessing: false,
    statusText: '',
    archivedAt: null,
    updatedAt: new Date().toISOString(),
    lastMessagePreview: '',
    lastAssistantSummary: '',
    brief: '',
    overview: '',
    messagesLoaded: true,
    hasUnread: false,
    queuedPrompt: null,
    ...overrides,
  }
}

function schedule(overrides: Partial<ThreadScheduleDto> = {}): ThreadScheduleDto {
  return {
    task_id: 1,
    status: 'waiting',
    placement: 'new',
    reason: '',
    waits_on: [{ id: 11, title: 'Adding a menu', review_status: 'active', status: 'running' }],
    queued_after: 0,
    forked_from: null,
    ...overrides,
  }
}

describe('scheduled threads', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    Object.values(agentService).forEach((fn) => fn.mockReset())
  })

  it('holds a dispatch that waits on other threads instead of starting it', async () => {
    const store = useAgentStore()
    const runs = vi.fn()
    store.setTaskRunner(runs)
    const menu = thread({ conversationId: 11, brief: 'Adding a menu', isProcessing: true })
    store.instances = [menu]
    agentService.getConversation.mockResolvedValue({ id: 12, schedule: schedule(), review_status: 'active' })

    store.startDispatchedTasks([{
      conversation_id: 12, title: 'Link the shop', brief: 'Link the shop from the menu',
      goal: 'Linking the shop', overview: '', variant_group: '', parent: 1,
      model_name: 'claude-opus-5-6', waiting: true, depends_on_threads: [11],
    }])
    await settle()

    expect(runs).not.toHaveBeenCalled()
    const held = store.instances.find(i => i.conversationId === 12)!
    expect(isHeldThread(held)).toBe(true)
    expect(store.scheduledThreads.map(i => i.conversationId)).toEqual([12])
    expect(store.workingThreads.map(i => i.conversationId)).toEqual([11])
    expect(held.schedule?.waits_on[0]?.title).toBe('Adding a menu')
  })

  it('holds a follow-up that waits on another thread, on a thread that had finished', async () => {
    const store = useAgentStore()
    const runs = vi.fn()
    store.setTaskRunner(runs)
    store.instances = [thread({ conversationId: 13, reviewStatus: 'accepted' })]
    agentService.getConversation.mockResolvedValue({ id: 13, schedule: schedule(), review_status: 'accepted' })

    store.startDispatchedTasks([{
      conversation_id: 13, title: 'Shop', brief: 'Link the menu', goal: 'Shop', overview: '',
      variant_group: '', parent: 1, model_name: 'claude-opus-5-6',
      follow_up: true, waiting: true, depends_on_threads: [11],
    }])
    await settle()

    expect(runs).not.toHaveBeenCalled()
    expect(isHeldThread(store.instances[0]!)).toBe(true)
  })

  it('follows a held thread once the server releases it', async () => {
    const store = useAgentStore()
    const runs = vi.fn()
    store.setTaskRunner(runs)
    const held = thread({ conversationId: 21, schedule: schedule() })
    store.instances = [held]

    agentService.getConversation.mockResolvedValue({
      id: 21, review_status: 'active', updated_at: new Date().toISOString(),
      schedule: schedule({ status: 'queued' }), queued_prompt: 'Link the shop', is_running: false,
    })
    await store.syncHeldThreads()
    await settle()

    expect(isHeldThread(held)).toBe(false)
    expect(runs).toHaveBeenCalledWith(held.id, 'Link the shop')
  })

  it('leaves a thread that is still waiting alone', async () => {
    const store = useAgentStore()
    const runs = vi.fn()
    store.setTaskRunner(runs)
    const held = thread({ conversationId: 31, schedule: schedule() })
    store.instances = [held]
    agentService.getConversation.mockResolvedValue({
      id: 31, review_status: 'active', updated_at: new Date().toISOString(),
      schedule: schedule({ status: 'blocked', waits_on: [{ id: 11, title: 'Adding a menu', review_status: 'failed', status: 'failed' }] }),
      queued_prompt: '', is_running: false,
    })

    await store.syncHeldThreads()
    await settle()

    expect(runs).not.toHaveBeenCalled()
    expect(held.schedule?.status).toBe('blocked')
    expect(store.scheduledThreads).toHaveLength(1)
  })
})

describe('schedule wording', () => {
  it('says what a held thread starts after, or what it is on hold for', () => {
    expect(scheduleLine(schedule({
      waits_on: [
        { id: 1, title: 'Adding a menu', review_status: 'active' },
        { id: 2, title: 'Adding a shop', review_status: 'active' },
      ],
    }))?.text).toBe('Starts after Adding a menu and Adding a shop')
    const blocked = schedule({
      status: 'blocked',
      waits_on: [{ id: 1, title: 'Adding a menu', review_status: 'failed', status: 'failed' }],
    })
    expect(scheduleLine(blocked)?.kind).toBe('blocked')
    expect(heldStatus(blocked)).toBe('On hold: Adding a menu stopped')
  })

  it('names the thread a fork started from, and says nothing for plain threads', () => {
    expect(scheduleLine(schedule({
      status: 'running', waits_on: [], placement: 'fork',
      forked_from: { id: 4, title: 'Redesigning home', review_status: 'active' },
    }))?.text).toBe('Forked from Redesigning home')
    expect(scheduleLine(schedule({ status: 'running', waits_on: [] }))).toBeNull()
    expect(scheduleLine(null)).toBeNull()
  })
})

describe('project memory', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    Object.values(agentService).forEach((fn) => fn.mockReset())
    localStorage.clear()
  })

  function memory(overrides: Partial<ProjectMemory> = {}): ProjectMemory {
    return {
      summary: 'A bakery site.',
      summary_max_chars: 1200,
      folders: [
        { id: 'app', label: 'About the app', entries: [] },
        {
          id: 'decisions',
          label: 'Decisions',
          entries: [{
            id: 7, path: 'decisions/colours', folder: 'decisions', title: 'Colours are navy and coral',
            body: '', kept: false, author: 'auto', updated_at: '',
          }],
        },
        { id: 'build', label: "How it's built", entries: [] },
        { id: 'preferences', label: 'How you like to work', entries: [] },
      ],
      version: 3,
      updated_at: null,
      tidied_at: null,
      changes: [],
      pending: [],
      ...overrides,
    }
  }

  it('shows the book as fresh until the memory has been looked at', async () => {
    const store = useAgentStore()
    store.projectId = '5'
    agentService.getMemory.mockResolvedValue(memory())

    await store.loadMemory()
    expect(store.memoryFresh).toBe(true)

    store.setMemoryViewing(true)
    expect(store.memoryFresh).toBe(false)
    // Remembered per project in this browser.
    expect(localStorage.getItem('imagi.memorySeen.5')).toBe('3')

    store.setMemoryViewing(false)
    agentService.getMemory.mockResolvedValue(memory({ version: 4 }))
    await store.loadMemory()
    expect(store.memoryFresh).toBe(true)
  })

  it('adds, edits and removes memories, and takes the new copy each time', async () => {
    const store = useAgentStore()
    store.projectId = '5'
    store.memory = memory()
    const added = memory({ version: 4 })
    const edited = memory({ version: 5 })
    const removed = memory({ version: 6 })
    const summarised = memory({ version: 7, summary: 'A bakery in town.' })
    agentService.addMemoryEntry.mockResolvedValue(added)
    agentService.editMemoryEntry.mockResolvedValue(edited)
    agentService.deleteMemoryEntry.mockResolvedValue(removed)
    agentService.saveMemorySummary.mockResolvedValue(summarised)

    await store.addMemoryEntry({ folder: 'app', title: 'Opens at 7', body: '' })
    expect(agentService.addMemoryEntry).toHaveBeenCalledWith('5', { folder: 'app', title: 'Opens at 7', body: '' })
    expect(store.memory).toEqual(added)

    await store.editMemoryEntry(7, { kept: true })
    expect(agentService.editMemoryEntry).toHaveBeenCalledWith(7, { kept: true })
    expect(store.memory).toEqual(edited)

    await store.deleteMemoryEntry(7)
    expect(agentService.deleteMemoryEntry).toHaveBeenCalledWith(7)
    expect(store.memory).toEqual(removed)

    await store.saveMemorySummary('A bakery in town.')
    expect(agentService.saveMemorySummary).toHaveBeenCalledWith('5', 'A bakery in town.')
    expect(store.memory).toEqual(summarised)
    // The user's own changes are not news to them.
    expect(store.memoryFresh).toBe(false)
    expect(memoryCount(store.memory)).toBe(1)
  })
})

describe('reading the memory', () => {
  const change = (
    author: ProjectMemoryChange['author'],
    lines: ProjectMemoryChange['lines'] = [],
    undone = false,
  ): ProjectMemoryChange => ({ id: 1, author, source: null, lines, created_at: '', undone })

  it('says what each change did, in a few words', () => {
    expect(describeLine({ op: 'add', text: 'Opens at 7', title: 'Opens at 7', path: 'app/opens-at-7' }))
      .toEqual({ mark: '+', text: 'Opens at 7', gone: false })
    expect(describeLine({ op: 'remove', text: 'Old menu', title: 'Old menu' }))
      .toEqual({ mark: '−', text: 'Old menu', gone: true })
    expect(describeLine({ op: 'summary', text: 'A bakery.', before: '' }).text).toBe('Rewrote the summary')
    expect(describeLine({ op: 'summary', text: '', before: 'A bakery.' }).text).toBe('Cleared the summary')
    const before = { path: 'app/x', folder: 'app' as const, title: 'Navy', body: '', kept: false }
    expect(describeLine({ op: 'update', text: 'Navy and coral', title: 'Navy and coral', body: '', kept: false, before }).text)
      .toBe('Navy → Navy and coral')
    expect(describeLine({ op: 'update', text: 'Navy', title: 'Navy', body: '', kept: true, before }).text).toBe('Kept Navy')
    // Older changes, from before memories had titles, still read.
    expect(describeLine({ op: 'add', text: 'A bakery', section: 'About the app' }).text).toBe('A bakery')
  })

  it('marks memories saved on their own since the user last looked', () => {
    const add = { op: 'add' as const, text: 'A', title: 'A', path: 'app/a' }
    const mine = { op: 'add' as const, text: 'B', title: 'B', path: 'app/b' }
    const old = { op: 'add' as const, text: 'C', title: 'C', path: 'app/c' }
    const m = {
      version: 5,
      changes: [change('tidy', [add]), change('user', [mine]), change('auto', [old])],
    } as unknown as ProjectMemory
    // Seen version 3: the newest two changes are new; the user's own is not news.
    expect([...freshPaths(m, 3)]).toEqual(['app/a'])
    // A first look marks nothing.
    expect(freshPaths(m, 0).size).toBe(0)
    // Undone changes are not marked.
    const undone = { ...m, changes: [change('tidy', [add], true)] } as ProjectMemory
    expect(freshPaths(undone, 4).size).toBe(0)
  })

  it('names who made a change', () => {
    const from = (author: ProjectMemoryChange['author'], source: ProjectMemoryChange['source'] = null): ProjectMemoryChange =>
      ({ id: 1, author, source, lines: [], created_at: '', undone: false })
    expect(changeByline(from('auto', { id: 1, kind: 'lead', title: '' }))).toBe('Saved from your chat')
    expect(changeByline(from('auto', { id: 2, kind: 'task', title: 'Menu page' }))).toBe('Saved from thread · Menu page')
    expect(changeByline(from('user'))).toBe('You')
    expect(changeByline(from('tidy'))).toBe('Daily tidy-up')
  })
})
