import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { useAgentStore } from '@/apps/imagi/build/stores/agentStore'
import AgentManagerPanel from '@/apps/imagi/build/components/organisms/sidebar/AgentManagerPanel.vue'
import AgentInstanceCard from '@/apps/imagi/build/components/molecules/sidebar/AgentInstanceCard.vue'
import { threadArt } from '@/apps/imagi/build/utils/threadArt'
import type { AgentInstance, CheckInDto } from '@/apps/imagi/build/types/services'

const NOW = new Date().toISOString()

const thread = (over: Partial<AgentInstance>) =>
  ({
    kind: 'task',
    isProcessing: false,
    archivedAt: null,
    reviewStatus: 'active',
    schedule: null,
    hasUnread: false,
    updatedAt: NOW,
    conversation: [],
    ...over,
  }) as AgentInstance

const question = (taskId: number, over: Partial<CheckInDto> = {}) =>
  ({
    id: 500 + taskId,
    kind: 'question',
    body: 'Should the header stay sticky?',
    options: ['Keep it sticky', 'Let it scroll'],
    status: 'pending',
    created_at: NOW,
    resolved_at: null,
    project_id: 1,
    lead_id: null,
    task: { id: taskId, title: 'Header', goal: 'Header', kind: 'task', review_status: 'input', variant_group: '', has_worktree: false, is_running: false },
    ...over,
  }) as CheckInDto

// Stub the heavy pieces that never render in the list view.
const stubs = {
  ChatConversation: true,
  ThreadComposer: true,
  ProjectMemoryPanel: true,
  WorkspacePaneHeader: true,
  TransitionGroup: false,
}

describe('Threads tab (Desk)', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('wears each thread in its own painted colour, keyed on its conversation', () => {
    const instance = thread({ id: 't1', conversationId: 41, title: 'Pricing page', isProcessing: true, overview: 'Laying out the three plans' })
    const card = mount(AgentInstanceCard, { props: { instance, isActive: false } })
    expect(card.find('.thread-swatch').attributes('data-art')).toBe(threadArt(41))
    expect(card.text()).toContain('Laying out the three plans')
    // A running thread carries a moving bar, not a list of steps.
    expect(card.find('.agent-card__bar i').exists()).toBe(true)
  })

  it('shows a lined-up thread with an empty bar and what it waits for', () => {
    const instance = thread({
      id: 't2',
      conversationId: 42,
      title: 'Checkout',
      schedule: { status: 'waiting', waits_on: [{ id: 41, title: 'Pricing page' }] } as any,
    })
    const card = mount(AgentInstanceCard, { props: { instance, isActive: false } })
    expect(card.text()).toContain('Starts after Pricing page')
    expect(card.find('.agent-card__bar--held').exists()).toBe(true)
    expect(card.find('.agent-card__bar i').exists()).toBe(false)
  })

  it('draws a finished thread as a compact row with a small swatch', () => {
    const instance = thread({ id: 't3', conversationId: 43, title: 'Footer', reviewStatus: 'accepted' })
    const card = mount(AgentInstanceCard, { props: { instance, isActive: false, compact: true } })
    expect(card.classes()).toContain('agent-card--compact')
    expect(card.find('.agent-card__line').exists()).toBe(false)
  })

  it('writes an older date short, like the Projects page', () => {
    const when = new Date()
    when.setDate(when.getDate() - 20)
    const instance = thread({ id: 't4', conversationId: 44, title: 'Gallery', reviewStatus: 'accepted', updatedAt: when.toISOString() })
    const card = mount(AgentInstanceCard, { props: { instance, isActive: false, compact: true } })
    const time = card.get('.agent-card__time').text()
    expect(time).not.toMatch(/\d+\/\d+\/\d{4}/)
    expect(time).toBe(when.toLocaleDateString(undefined, when.getFullYear() === new Date().getFullYear()
      ? { month: 'short', day: 'numeric' }
      : { month: 'short', day: 'numeric', year: 'numeric' }))
  })

  it('lays the list out as a desk: away panel, Needs you inbox, In progress tiles, Finished rows', async () => {
    const store = useAgentStore()
    store.instances = [
      thread({ id: 'w', conversationId: 1, title: 'Pricing page', isProcessing: true }),
      thread({ id: 'q', conversationId: 2, title: 'Header', reviewStatus: 'input' }),
      thread({ id: 'f', conversationId: 3, title: 'Footer', reviewStatus: 'accepted', hasUnread: true }),
    ]
    store.checkIns = [question(2)]
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()

    const text = wrapper.text()
    expect(text).toContain('While you were away')
    expect(text).toContain('1 thread finished')
    expect(text).toContain('Needs you')
    expect(text).toContain('Should the header stay sticky?')
    expect(text).toContain('In progress')
    expect(text).toContain('Finished')
    // Order on the desk: away, then the inbox, then work, then done.
    const order = ['While you were away', 'Needs you', 'In progress', 'Finished'].map(t => text.indexOf(t))
    expect([...order].sort((a, b) => a - b)).toEqual(order)
    // The fleet meter is gone; the tiles carry the state now.
    expect(wrapper.find('.fleet-meter__seg--working').exists()).toBe(false)
    expect(wrapper.findAll('.agent-card--compact')).toHaveLength(1)
  })

  it('answers a thread’s question from the inbox with one tap', async () => {
    const store = useAgentStore()
    store.instances = [thread({ id: 'q', conversationId: 2, title: 'Header', reviewStatus: 'input' })]
    store.checkIns = [question(2)]
    const answer = vi.spyOn(store, 'answerCheckIn').mockImplementation(() => {})
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()

    const pick = wrapper.findAll('.desk-ask button').find(b => b.text() === 'Let it scroll')
    expect(pick).toBeTruthy()
    await pick!.trigger('click')
    expect(answer).toHaveBeenCalledWith(store.checkIns[0], 'Let it scroll')
  })

  it('opens a waiting thread that has no question to answer in place', async () => {
    const store = useAgentStore()
    store.instances = [thread({ id: 'r', conversationId: 5, title: 'Takes', reviewStatus: 'ready', lastMessagePreview: 'Two takes are ready' })]
    const open = vi.spyOn(store, 'openThread').mockResolvedValue(undefined as any)
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()

    expect(wrapper.text()).toContain('Two takes are ready')
    await wrapper.get('.desk-ask__open').trigger('click')
    expect(open).toHaveBeenCalledWith('r')
  })

  it('heads an opened thread with its job, in the same colour as its tile', async () => {
    const store = useAgentStore()
    store.instances = [thread({ id: 'w', conversationId: 9, title: 'Pricing page', isProcessing: true, brief: 'Build a pricing page with three plans' })]
    store.openedThreadId = 'w'
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()

    const job = wrapper.get('.thread-job')
    expect(job.text()).toContain('Build a pricing page with three plans')
    expect(job.find('.thread-swatch').attributes('data-art')).toBe(threadArt(9))
    expect(job.find('.thread-job__bar').exists()).toBe(true)
  })
})
