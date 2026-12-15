import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ProgressTray from '../ProgressTray.vue'
import { threadArt } from '@/apps/imagi/build/utils/threadArt'
import type { AgentInstance } from '@/apps/imagi/build/types/services'

let nextId = 10

function makeTask(overrides: Partial<AgentInstance> = {}): AgentInstance {
  nextId += 1
  return {
    id: `inst-${nextId}`,
    conversationId: nextId,
    title: 'Add a contact page',
    kind: 'task',
    parentId: 1,
    reviewStatus: 'active',
    variantGroup: '',
    hasWorktree: true,
    totalTokens: null,
    selectedModelId: 'claude-opus-5-5',
    selectedEffort: 'medium',
    selectedFile: null,
    conversation: [],
    isProcessing: false,
    statusText: '',
    archivedAt: null,
    updatedAt: new Date().toISOString(),
    lastMessagePreview: '',
    lastAssistantSummary: '',
    brief: 'Adding a contact page',
    overview: '',
    messagesLoaded: true,
    hasUnread: false,
    queuedPrompt: null,
    ...overrides,
  } as AgentInstance
}

const tileJobs = (wrapper: ReturnType<typeof mount>) =>
  wrapper.findAll('.progress-tile__job').map(t => t.text())

describe('ProgressTray', () => {
  it('is not drawn when nothing is going on', () => {
    const wrapper = mount(ProgressTray, { props: { threads: [] } })
    expect(wrapper.find('.progress-tray').exists()).toBe(false)
  })

  it('shows each open job as a painted tile with its count', () => {
    const a = makeTask({ isProcessing: true, brief: 'Adding a booking form' })
    const b = makeTask({ isProcessing: true, brief: 'Writing the about page' })
    const wrapper = mount(ProgressTray, { props: { threads: [a, b] } })

    expect(wrapper.find('.progress-tray__count').text()).toBe('2')
    expect(tileJobs(wrapper)).toEqual(['Adding a booking form', 'Writing the about page'])
    const art = wrapper.findAll('.progress-tile__art')
    // Each tile wears its thread's colour, keyed by conversation id.
    expect(art[0].attributes('data-art')).toBe(threadArt(a.conversationId))
    expect(art[1].attributes('data-art')).toBe(threadArt(b.conversationId))
  })

  it('puts the jobs that need you first', () => {
    const working = makeTask({ isProcessing: true, brief: 'Working one' })
    const next = makeTask({ brief: 'Lined up', schedule: { status: 'waiting' } as AgentInstance['schedule'] })
    const asking = makeTask({ reviewStatus: 'input', brief: 'Asking one' })
    const stopped = makeTask({ reviewStatus: 'failed', brief: 'Stopped one' })
    const wrapper = mount(ProgressTray, { props: { threads: [working, next, asking, stopped] } })

    expect(tileJobs(wrapper)).toEqual(['Asking one', 'Stopped one', 'Working one', 'Lined up'])
    expect(wrapper.findAll('.progress-tile__status').map(s => s.text())).toEqual([
      'Needs your answer', 'Stopped', 'Working', 'Up next',
    ])
  })

  it('shows the moving bar only while a run is going', () => {
    const working = makeTask({ isProcessing: true })
    const asking = makeTask({ reviewStatus: 'input' })
    const wrapper = mount(ProgressTray, { props: { threads: [working, asking] } })
    expect(wrapper.findAll('.progress-tile__bar')).toHaveLength(1)
    expect(wrapper.find('.progress-tile--working .progress-tile__bar').exists()).toBe(true)
  })

  it('opens the thread a tile stands for', async () => {
    const task = makeTask({ isProcessing: true })
    const wrapper = mount(ProgressTray, { props: { threads: [task] } })
    await wrapper.find('.progress-tile').trigger('click')
    expect(wrapper.emitted('open')).toEqual([[task.conversationId]])
  })

  it('falls back to the title when a job has no brief', () => {
    const task = makeTask({ isProcessing: true, brief: '', title: 'Contact page' })
    const wrapper = mount(ProgressTray, { props: { threads: [task] } })
    expect(tileJobs(wrapper)).toEqual(['Contact page'])
  })
})
