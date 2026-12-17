import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import ThreadComposer from '../ThreadComposer.vue'
import { useAgentStore } from '@/apps/imagi/build/stores/agentStore'
import { useAIAccountsStore } from '@/apps/imagi/build/stores/aiAccountsStore'
import { useUsageStore } from '@/shared/stores/usage'
import type { AgentInstance } from '@/apps/imagi/build/types/services'

// The composer fetches usage when it mounts and as runs finish. There is no
// server here, so give each store a quiet fetch (tests can still spy on it).
vi.mock('@/shared/stores/usage', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/shared/stores/usage')>()
  const quiet = new WeakSet<object>()
  return {
    ...real,
    useUsageStore: (...args: Parameters<typeof real.useUsageStore>) => {
      const store = real.useUsageStore(...args)
      if (!quiet.has(store)) {
        quiet.add(store)
        store.fetchUsage = async () => {}
      }
      return store
    },
  }
})

vi.mock('@/apps/imagi/build/services/agentService', () => ({
  AgentService: { updateConversation: vi.fn(() => Promise.resolve({})) },
}))

function makeThread(overrides: Partial<AgentInstance> = {}): AgentInstance {
  return {
    id: 'inst-thread',
    conversationId: 42,
    title: 'Booking page',
    kind: 'task',
    parentId: 1,
    reviewStatus: 'input',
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
    brief: '',
    overview: '',
    messagesLoaded: true,
    hasUnread: false,
    queuedPrompt: null,
    ...overrides,
  }
}

function mountFor(thread: AgentInstance) {
  const store = useAgentStore()
  store.instances = [thread]
  // The store hands back its reactive copy; the component reads that one.
  const instance = store.instances[0]!
  return { store, wrapper: mount(ThreadComposer, { props: { instance } }) }
}

describe('ThreadComposer', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('sends what the user types to the thread and clears the box', async () => {
    const { store, wrapper } = mountFor(makeThread())
    const steer = vi.spyOn(store, 'steerThread').mockReturnValue(true)

    await wrapper.find('textarea').setValue('We are open Saturdays, 9 to 1')
    await wrapper.find('button.btn-send').trigger('click')

    expect(steer).toHaveBeenCalledWith('inst-thread', 'We are open Saturdays, 9 to 1')
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toBe('')
  })

  it('sends on Enter', async () => {
    const { store, wrapper } = mountFor(makeThread())
    const steer = vi.spyOn(store, 'steerThread').mockReturnValue(true)

    await wrapper.find('textarea').setValue('keep going')
    await wrapper.find('textarea').trigger('keydown', { key: 'Enter' })

    expect(steer).toHaveBeenCalledWith('inst-thread', 'keep going')
  })

  it('says the thread can be steered', () => {
    const { wrapper } = mountFor(makeThread({ reviewStatus: 'accepted' }))
    expect(wrapper.find('textarea').attributes('placeholder')).toBe('Steer this thread…')
  })

  it('asks for an answer when the thread is waiting on one', () => {
    const { wrapper } = mountFor(makeThread({ reviewStatus: 'input' }))
    expect(wrapper.find('textarea').attributes('placeholder')).toBe('Answer this thread, or steer it somewhere else…')
  })

  it('wears the coordinator composer: model and reasoning, usage, and the mic button', () => {
    const { wrapper } = mountFor(makeThread())
    const chips = wrapper.findAll('button.control-chip').map(c => c.attributes('aria-label'))
    expect(chips).toEqual(['Model and thinking', 'Usage limits'])
    expect(wrapper.find('button.btn-send').exists()).toBe(true)
  })

  it('fits the model menu in the room above the composer, not a viewport guess', async () => {
    // A phone: the pane clips at y=150 (under the top bar and view switcher)
    // and the composer starts at y=520, so the menu gets the 356px between,
    // less its gaps, whatever 100vh says.
    const clip = document.createElement('div')
    clip.style.overflow = 'hidden'
    clip.className = 'pane-clip'
    document.body.appendChild(clip)
    const rect = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      const top = this.classList.contains('pane-clip') ? 150 : 520
      return { top, bottom: top, left: 0, right: 0, width: 0, height: 0, x: 0, y: top, toJSON: () => ({}) } as DOMRect
    })
    const store = useAgentStore()
    store.instances = [makeThread()]
    const wrapper = mount(ThreadComposer, { props: { instance: store.instances[0]! }, attachTo: clip })

    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    await flushPromises()
    // The composer sets the room on itself; the panel's scroll body reads it.
    let room = ''
    for (let p = wrapper.find('#tune-panel').element.parentElement; p && !room; p = p.parentElement) {
      room = p.style.getPropertyValue('--pop-room')
    }
    expect(room).toBe('356px')

    wrapper.unmount()
    rect.mockRestore()
    clip.remove()
  })

  it('changes the model on this thread only', async () => {
    const { store, wrapper } = mountFor(makeThread())
    const setModel = vi.spyOn(store, 'setInstanceModel').mockImplementation(() => {})
    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    await wrapper.find('[data-testid="tune-open-model"]').trigger('click')
    const fable = wrapper.findAll('#tune-panel button.model-row').find(r => r.text().includes('Fable'))!
    await fable.trigger('click')
    expect(setModel).toHaveBeenCalledWith('inst-thread', 'claude-fable-5-2')
  })

  it('shows one AI account at a time, switched from the menu head', async () => {
    const { store, wrapper } = mountFor(makeThread())
    const setModel = vi.spyOn(store, 'setInstanceModel').mockImplementation(() => {})
    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    // No speed choice on a Claude model.
    expect(wrapper.find('[data-testid="tune-open-speed"]').exists()).toBe(false)
    await wrapper.find('[data-testid="tune-open-model"]').trigger('click')
    const rows = () => wrapper.findAll('#tune-panel button.model-row').map(r => r.text())
    expect(rows().some(r => r.includes('Opus'))).toBe(true)
    expect(rows().some(r => r.includes('Sol'))).toBe(false)

    await wrapper.find('[data-testid="model-account-chatgpt"]').trigger('click')
    expect(rows().map(r => r.split(' ')[0])).toEqual(['Luna', 'Terra', 'Sol', 'Astra'])
    expect(setModel).not.toHaveBeenCalled()
    const sol = wrapper.findAll('#tune-panel button.model-row').find(r => r.text().startsWith('Sol'))!
    await sol.trigger('click')
    expect(setModel).toHaveBeenCalledWith('inst-thread', 'gpt-6.2-sol')
  })

  it('shows only the AI accounts the person has connected', async () => {
    useAIAccountsStore().$patch({ connected: ['chatgpt'], loaded: true })
    // The thread is on a Claude model, but only ChatGPT is connected.
    const { wrapper } = mountFor(makeThread())
    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    await wrapper.find('[data-testid="tune-open-model"]').trigger('click')
    expect(wrapper.find('[data-testid="model-account-toggle"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="model-account-single"]').text()).toBe('ChatGPT')
    const rows = wrapper.findAll('#tune-panel button.model-row').map(r => r.text().split(' ')[0])
    expect(rows).toEqual(['Luna', 'Terra', 'Sol', 'Astra'])
  })

  it('switches between connected accounts from the menu head', async () => {
    useAIAccountsStore().$patch({ connected: ['chatgpt', 'claude'], loaded: true })
    const { wrapper } = mountFor(makeThread())
    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    await wrapper.find('[data-testid="tune-open-model"]').trigger('click')
    const toggle = wrapper.find('[data-testid="model-account-toggle"]')
    expect(toggle.findAll('button').map(b => b.text())).toEqual(['ChatGPT', 'Claude'])
    // Opens on the account of the model in use.
    expect(wrapper.find('[data-testid="model-account-claude"]').attributes('aria-checked')).toBe('true')
  })

  it('shows Gemini models as coming soon, and does not let them be picked', async () => {
    const { store, wrapper } = mountFor(makeThread())
    const setModel = vi.spyOn(store, 'setInstanceModel').mockImplementation(() => {})
    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    await wrapper.find('[data-testid="tune-open-model"]').trigger('click')
    const toggle = wrapper.find('[data-testid="model-account-toggle"]')
    expect(toggle.findAll('button').map(b => b.text())).toEqual(['ChatGPT', 'Claude', 'Gemini'])
    await wrapper.find('[data-testid="model-account-gemini"]').trigger('click')
    const rows = wrapper.findAll('#tune-panel button.model-row')
    expect(rows.map(r => r.text().split(' ')[0])).toEqual(['Flash', 'Pro'])
    expect(rows.every(r => r.text().includes('Coming soon'))).toBe(true)
    expect(rows.every(r => r.attributes('disabled') !== undefined)).toBe(true)
    expect(wrapper.find('[data-testid="model-coming-soon"]').text()).toContain('Gemini models are coming soon')
    await rows[1]!.trigger('click')
    expect(setModel).not.toHaveBeenCalled()
  })

  it('says what to do when no AI account is connected', async () => {
    useAIAccountsStore().$patch({ connected: [], loaded: true })
    const { wrapper } = mountFor(makeThread())
    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    await wrapper.find('[data-testid="tune-open-model"]').trigger('click')
    expect(wrapper.find('[data-testid="model-no-accounts"]').text()).toContain('No AI account is connected yet')
    expect(wrapper.findAll('#tune-panel button.model-row')).toHaveLength(0)
  })

  it("shows the week's usage on the chip once it is known", async () => {
    const usage = useUsageStore()
    vi.spyOn(usage, 'fetchUsage').mockResolvedValue()
    const { wrapper } = mountFor(makeThread())
    expect(wrapper.find('[data-testid="usage-chip-text"]').text()).toBe('Usage')
    usage.weekly = { usedUsd: 3, limitUsd: 20, resetsAt: null }
    await wrapper.vm.$nextTick()
    expect(wrapper.find('[data-testid="usage-chip-text"]').text()).toBe('15% used')
  })

  it('shows a card per AI subscription with Imagi\'s own counts', async () => {
    const usage = useUsageStore()
    vi.spyOn(usage, 'fetchUsage').mockResolvedValue()
    usage.subscriptions = [
      { account: 'chatgpt', name: 'ChatGPT', connected: true, repliesSession: 1, repliesWeek: 12, limitReachedAt: null },
      { account: 'gemini', name: 'Gemini', connected: true, repliesSession: 0, repliesWeek: 0, limitReachedAt: null },
    ]
    const { wrapper } = mountFor(makeThread())
    await wrapper.find('button[aria-label="Usage limits"]').trigger('click')
    const cards = wrapper.findAll('[data-testid="usage-subscription"]')
    expect(cards).toHaveLength(2)
    expect(cards[0]!.text()).toContain('ChatGPT')
    expect(cards[0]!.text()).toContain('Your plan')
    expect(cards[0]!.find('[data-testid="usage-session"]').text()).toBe('1 reply')
    expect(cards[0]!.find('[data-testid="usage-week"]').text()).toBe('12 replies')
    expect(cards[0]!.find('a').attributes('href')).toBe('https://chatgpt.com/')
    expect(cards[1]!.text()).toContain('Gemini')
    expect(cards[1]!.find('a').exists()).toBe(false)
    // Never a bar: no provider says how much of a plan is used.
    expect(cards[0]!.find('[style*="width"]').exists()).toBe(false)
  })

  it('says when a plan hit its limit, on the card and the chip', async () => {
    const usage = useUsageStore()
    vi.spyOn(usage, 'fetchUsage').mockResolvedValue()
    usage.weekly = { usedUsd: 3, limitUsd: 20, resetsAt: null }
    usage.subscriptions = [
      { account: 'chatgpt', name: 'ChatGPT', connected: true, repliesSession: 5, repliesWeek: 5,
        limitReachedAt: new Date().toISOString() },
    ]
    const { wrapper } = mountFor(makeThread())
    expect(wrapper.find('[data-testid="usage-chip-text"]').text()).toBe('Limit reached')
    await wrapper.find('button[aria-label="Usage limits"]').trigger('click')
    expect(wrapper.find('[data-testid="usage-subscription-status"]').text()).toBe('Limit reached')
    expect(wrapper.find('[data-testid="usage-limit-note"]').text()).toContain('Your ChatGPT plan hit its usage limit at')
  })

  it('says how to see subscriptions when none is connected', async () => {
    const usage = useUsageStore()
    vi.spyOn(usage, 'fetchUsage').mockResolvedValue()
    const { wrapper } = mountFor(makeThread())
    await wrapper.find('button[aria-label="Usage limits"]').trigger('click')
    expect(wrapper.find('[data-testid="usage-no-subscriptions"]').text()).toContain('Connect ChatGPT or Gemini')
  })

  it('refreshes usage when the last run finishes', async () => {
    vi.useFakeTimers()
    const usage = useUsageStore()
    const fetch = vi.spyOn(usage, 'fetchUsage').mockResolvedValue()
    const { store } = mountFor(makeThread({ isProcessing: true }))
    fetch.mockClear()
    store.instances[0]!.isProcessing = false
    await Promise.resolve()
    vi.advanceTimersByTime(2000)
    expect(fetch).toHaveBeenCalledTimes(1)
    vi.useRealTimers()
  })

  it('offers Fast and Ultrafast on an OpenAI model, with what they cost', async () => {
    const { store, wrapper } = mountFor(makeThread({ selectedModelId: 'gpt-6.2-sol' }))
    const setTier = vi.spyOn(store, 'setInstanceServiceTier')
    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    // An OpenAI model adds a speed row to the first page.
    expect(wrapper.find('[data-testid="tune-open-speed"]').text()).toContain('Standard')
    await wrapper.find('[data-testid="tune-open-speed"]').trigger('click')
    const speed = wrapper.find('[data-testid="speed-options"]')
    expect(speed.text()).toContain('2x price')
    expect(speed.text()).toContain('6x price')
    const note = () => wrapper.find('[data-testid="speed-cost-note"]')
    expect(note().text()).toContain('six times')
    expect(note().classes()).not.toContain('tune-note--cost')

    // A tap picks it and goes back to the first page, which shows it.
    await wrapper.find('[data-testid="speed-ultrafast"]').trigger('click')
    expect(setTier).toHaveBeenCalledWith('inst-thread', 'ultrafast')
    expect(wrapper.find('[data-testid="tune-open-speed"]').text()).toContain('Ultrafast')
    expect(wrapper.find('button[aria-label="Model and thinking"]').text()).toContain('Sol · Medium · Ultrafast')
    await wrapper.find('[data-testid="tune-open-speed"]').trigger('click')
    expect(note().classes()).toContain('tune-note--cost')
    // Max is Claude's alone.
    await wrapper.find('[data-testid="tune-back"]').trigger('click')
    await wrapper.find('[data-testid="tune-open-thinking"]').trigger('click')
    expect(wrapper.findAll('.effort-bar')).toHaveLength(4)
  })

  it('keeps Ultrafast off a model that lacks it', async () => {
    const { wrapper } = mountFor(makeThread({ selectedModelId: 'gpt-6-luna', serviceTier: 'ultrafast' }))
    await wrapper.find('button[aria-label="Model and thinking"]').trigger('click')
    await wrapper.find('[data-testid="tune-open-speed"]').trigger('click')
    const ultrafast = wrapper.find('[data-testid="speed-ultrafast"]')
    expect(ultrafast.attributes('disabled')).toBeDefined()
    expect(ultrafast.text()).toContain('On Sol')
    expect(ultrafast.text()).not.toContain('Astra')
    expect(wrapper.find('[data-testid="speed-standard"]').attributes('aria-checked')).toBe('true')
  })

  it('stops this thread, not the coordinator, from a tap mid-run', async () => {
    const { store, wrapper } = mountFor(makeThread({ reviewStatus: 'active', isProcessing: true }))
    const abort = vi.spyOn(store, 'abortInstanceRun').mockImplementation(() => {})
    await wrapper.find('button.btn-send').trigger('click')
    expect(abort).toHaveBeenCalledWith('inst-thread')
  })

  it('shows a message queued behind a live run, and cancels it', async () => {
    const { store, wrapper } = mountFor(
      makeThread({ reviewStatus: 'active', isProcessing: true, queuedPrompt: 'Make it bold' })
    )
    expect(wrapper.text()).toContain('Make it bold')

    await wrapper.find('button[aria-label="Cancel queued message"]').trigger('click')
    expect(store.instances[0]!.queuedPrompt).toBeNull()
  })

  it('has no box for a discarded thread, only the way back', async () => {
    const { wrapper } = mountFor(makeThread({ reviewStatus: 'dismissed' }))
    expect(wrapper.find('textarea').exists()).toBe(false)
    expect(wrapper.text()).toContain('discarded')

    await wrapper.find('button').trigger('click')
    expect(wrapper.emitted('back')).toHaveLength(1)
  })

  it('offers Try again on a thread that stopped, which retries it', async () => {
    const { store, wrapper } = mountFor(makeThread({ reviewStatus: 'failed' }))
    const retry = vi.spyOn(store, 'retryTask').mockImplementation(() => {})

    const button = wrapper.findAll('button').find(b => b.text() === 'Try again')!
    await button.trigger('click')

    expect(retry).toHaveBeenCalledWith(42)
  })
})
