import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { useAgentStore } from '@/apps/imagi/build/stores/agentStore'
import AgentManagerPanel from '@/apps/imagi/build/components/organisms/sidebar/AgentManagerPanel.vue'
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

  it('shows every thread as the same slim card the coordinator chat uses', async () => {
    const store = useAgentStore()
    store.instances = [
      thread({ id: 'w', conversationId: 41, title: 'Pricing page', isProcessing: true, overview: 'Laying out the three plans' }),
      thread({ id: 'f', conversationId: 43, title: 'Footer', reviewStatus: 'accepted' }),
    ]
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()
    // Finished threads sit in a closed dropdown; open it to see them.
    await wrapper.get('.desk-finished__toggle').trigger('click')

    const cards = wrapper.findAll('.thread-card')
    expect(cards.map(c => c.get('.thread-card__title').text())).toEqual(['Pricing page', 'Footer'])
    expect(cards[0].classes()).toContain('thread-card--working')
    expect(cards[1].classes()).toContain('thread-card--finished')
    // No painted squares any more.
    expect(wrapper.find('.thread-swatch').exists()).toBe(false)
  })

  it('retries a failed thread from its card', async () => {
    const store = useAgentStore()
    store.instances = [thread({ id: 'x', conversationId: 7, title: 'Gallery', reviewStatus: 'failed' })]
    const retry = vi.spyOn(store, 'retryTask').mockImplementation(() => {})
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()

    await wrapper.get('.thread-card__action').trigger('click')
    expect(retry).toHaveBeenCalledWith(7)
  })

  it('lays the list out as a desk: summary, Needs you inbox, In progress, Finished', async () => {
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
    expect(text).toContain('1 thread finished while you were away')
    expect(text).toContain('Needs you')
    expect(text).toContain('Should the header stay sticky?')
    expect(text).toContain('In progress')
    expect(text).toContain('Finished')
    // Order on the desk: the summary, then the inbox, then work, then done.
    const order = ['1 thread working', 'Needs you', 'In progress', 'Finished'].map(t => text.indexOf(t))
    expect([...order].sort((a, b) => a - b)).toEqual(order)
    // The fleet meter is gone; the cards carry the state now.
    expect(wrapper.find('.fleet-meter__seg--working').exists()).toBe(false)
    // Finished cards stay hidden until the dropdown opens.
    expect(wrapper.findAll('.thread-card--finished')).toHaveLength(0)
    await wrapper.get('.desk-finished__toggle').trigger('click')
    expect(wrapper.findAll('.thread-card--finished')).toHaveLength(1)
  })

  it('shows no fleet status line, whether threads are working or all finished', async () => {
    const store = useAgentStore()
    store.instances = [
      thread({ id: 'w', conversationId: 1, title: 'Pricing page', isProcessing: true }),
      thread({ id: 'f', conversationId: 3, title: 'Footer', reviewStatus: 'accepted' }),
    ]
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()
    expect(wrapper.text()).not.toContain('1 working')
    expect(wrapper.find('.ws-fleet-line').exists()).toBe(false)
    expect(wrapper.findComponent({ name: 'WorkspacePaneHeader' }).attributes('status')).toBeFalsy()

    store.instances = [thread({ id: 'f', conversationId: 3, title: 'Footer', reviewStatus: 'accepted' })]
    await nextTick()
    expect(wrapper.text()).not.toContain('All threads finished')
  })

  it('sums up how many threads are working and what is waiting on you', async () => {
    const store = useAgentStore()
    store.instances = [
      thread({ id: 'w1', conversationId: 1, title: 'Pricing page', isProcessing: true }),
      thread({ id: 'w2', conversationId: 4, title: 'Gallery', isProcessing: true }),
      thread({ id: 'q', conversationId: 2, title: 'Header', reviewStatus: 'input' }),
      thread({ id: 'x', conversationId: 5, title: 'Checkout', reviewStatus: 'failed' }),
    ]
    store.checkIns = [question(2)]
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()

    const summary = wrapper.get('.desk-summary')
    expect(summary.get('.desk-summary__working').text()).toBe('2 threads working')
    expect(summary.find('.desk-summary__working .iw-live').exists()).toBe(true)
    const waiting = summary.get('.desk-summary__waiting')
    expect(waiting.text()).toContain('2 waiting on you')
    const asks = waiting.findAll('.desk-summary__ask').map(b => b.findAll('span').map(s => s.text()))
    expect(asks).toEqual([['Header', 'Asked you a question'], ['Checkout', 'Stopped. Try again or discard it']])
    expect(summary.find('.desk-summary__away').exists()).toBe(false)
  })

  it('says when nothing is working or waiting, and hides the summary with no threads', async () => {
    const store = useAgentStore()
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()
    expect(wrapper.find('.desk-summary').exists()).toBe(false)

    store.instances = [thread({ id: 'f', conversationId: 3, title: 'Footer', reviewStatus: 'accepted' })]
    await nextTick()
    const summary = wrapper.get('.desk-summary')
    expect(summary.text()).toContain('No threads working')
    expect(summary.text()).toContain('Nothing waiting on you')
    expect(summary.find('.desk-summary__ask').exists()).toBe(false)
  })

  it('brings a waiting thread’s inbox card into view from the summary', async () => {
    const store = useAgentStore()
    store.instances = [thread({ id: 'q', conversationId: 2, title: 'Header', reviewStatus: 'input' })]
    store.checkIns = [question(2)]
    const open = vi.spyOn(store, 'openThread').mockResolvedValue(undefined as never)
    const wrapper = mount(AgentManagerPanel, { global: { stubs }, attachTo: document.body })
    await nextTick()

    const card = wrapper.get('[data-thread-id="q"]')
    const scroll = vi.fn()
    ;(card.element as HTMLElement).scrollIntoView = scroll
    await wrapper.get('.desk-summary__ask').trigger('click')
    expect(scroll).toHaveBeenCalled()
    expect(card.classes()).toContain('desk-ask--flash')
    expect(open).not.toHaveBeenCalled()
    wrapper.unmount()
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

    await wrapper.get('.desk-ask .thread-card__toggle').trigger('click')
    expect(wrapper.text()).toContain('Two takes are ready')
    await wrapper.get('.desk-ask .thread-card__title').trigger('click')
    expect(open).toHaveBeenCalledWith('r')
  })

  it('heads an opened thread with its job and the bar while it runs', async () => {
    const store = useAgentStore()
    store.instances = [thread({ id: 'w', conversationId: 9, title: 'Pricing page', isProcessing: true, brief: 'Build a pricing page with three plans' })]
    store.openedThreadId = 'w'
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()

    const job = wrapper.get('.thread-job')
    expect(job.text()).toContain('Build a pricing page with three plans')
    expect(job.find('.thread-swatch').exists()).toBe(false)
    expect(job.find('.thread-job__bar').exists()).toBe(true)
  })

  it('keeps finished threads in a closed dropdown that shows five at a time', async () => {
    const store = useAgentStore()
    store.instances = Array.from({ length: 12 }, (_, i) =>
      thread({ id: `f${i}`, conversationId: 100 + i, title: `Done ${i}`, reviewStatus: 'accepted' }),
    )
    const wrapper = mount(AgentManagerPanel, { global: { stubs } })
    await nextTick()

    const toggle = wrapper.get('.desk-finished__toggle')
    expect(toggle.text()).toContain('12')
    expect(toggle.attributes('aria-expanded')).toBe('false')
    expect(wrapper.findAll('.thread-card--finished')).toHaveLength(0)

    await toggle.trigger('click')
    expect(toggle.attributes('aria-expanded')).toBe('true')
    expect(wrapper.findAll('.thread-card--finished')).toHaveLength(5)

    await wrapper.get('.desk-finished__more').trigger('click')
    expect(wrapper.findAll('.thread-card--finished')).toHaveLength(10)
    await wrapper.get('.desk-finished__more').trigger('click')
    expect(wrapper.findAll('.thread-card--finished')).toHaveLength(12)
    expect(wrapper.find('.desk-finished__more').exists()).toBe(false)

    // Closing and reopening starts again at five.
    await toggle.trigger('click')
    expect(wrapper.findAll('.thread-card--finished')).toHaveLength(0)
    await toggle.trigger('click')
    expect(wrapper.findAll('.thread-card--finished')).toHaveLength(5)
  })
})
