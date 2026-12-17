import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ChatConversation from '../organisms/chat/ChatConversation.vue'
import { useAgentStore } from '@/apps/imagi/build/stores/agentStore'
import type { AgentInstance, AIMessage } from '@/apps/imagi/build/types/services'

const user = (content: string): AIMessage => ({
  role: 'user', content, timestamp: '2026-01-01T00:00:00Z', id: 'u1',
})
const assistant = (content: string): AIMessage => ({
  role: 'assistant', content, timestamp: '2026-01-01T00:00:01Z', id: 'a1',
})

/** A dispatched subagent as the store holds it. Idle and unstarted unless a
 *  test says otherwise — every card state is one override away. */
const taskInstance = (overrides: Partial<AgentInstance> = {}): AgentInstance => ({
  id: 'inst-1',
  conversationId: 7,
  title: 'Contact page',
  kind: 'task',
  parentId: null,
  reviewStatus: '',
  variantGroup: '',
  hasWorktree: false,
  totalTokens: null,
  selectedModelId: null,
  selectedEffort: 'medium',
  selectedFile: null,
  conversation: [],
  isProcessing: false,
  statusText: '',
  archivedAt: null,
  updatedAt: '2026-01-01T00:00:00Z',
  lastMessagePreview: '',
  lastAssistantSummary: '',
  brief: '',
  overview: '',
  messagesLoaded: true,
  hasUnread: false,
  queuedPrompt: null,
  ...overrides,
} as AgentInstance)

const indicatorText = (wrapper: ReturnType<typeof mount>) => {
  const indicator = wrapper.find('.agent-status')
  return indicator.exists() ? indicator.element.textContent?.trim() : null
}

describe('ChatConversation activity indicator', () => {
  // Dispatch cards read subagent state straight from the store, so the
  // component needs a pinia even when the transcript has no cards in it.
  beforeEach(() => setActivePinia(createPinia()))

  const mountWith = (props: object) =>
    mount(ChatConversation, { props: { messages: [user('hi')], ...props } })

  it('shows the status while the agent has not started replying', () => {
    const wrapper = mountWith({ isProcessing: true, statusText: 'Thinking…' })
    expect(indicatorText(wrapper)).toBe('Thinking…')
  })

  it('falls back to a generic label without a status', () => {
    const wrapper = mountWith({ isProcessing: true })
    expect(indicatorText(wrapper)).toBe('Working…')
  })

  it('hides while the reply is streaming in', () => {
    // The growing assistant message already shows progress; a second
    // indicator under it would just dangle.
    const wrapper = mountWith({
      isProcessing: true,
      statusText: '',
      messages: [user('hi'), assistant('partial reply')],
    })
    expect(indicatorText(wrapper)).toBeNull()
  })

  it('returns with tool activity after text has streamed', () => {
    const wrapper = mountWith({
      isProcessing: true,
      statusText: 'Editing project files…',
      messages: [user('hi'), assistant('working on it')],
    })
    expect(indicatorText(wrapper)).toBe('Editing project files…')
  })

  it('lands directly under the message that started the run', () => {
    // The whole point of the indicator living here rather than in the
    // masthead: you send something and the answer to "is it doing anything?"
    // appears where you are already looking.
    const wrapper = mountWith({ isProcessing: true, statusText: 'Thinking…' })
    const rows = wrapper.findAll('.msg-row')
    expect(rows[rows.length - 1].find('.agent-status').exists()).toBe(true)
  })

  it('follows the run from step to step', async () => {
    const wrapper = mountWith({ isProcessing: true, statusText: 'Thinking…' })
    await wrapper.setProps({ statusText: 'Editing project files…' })
    expect(indicatorText(wrapper)).toBe('Editing project files…')
  })

  it('hides when the run is over', () => {
    const wrapper = mountWith({
      isProcessing: false,
      messages: [user('hi'), assistant('done')],
    })
    expect(indicatorText(wrapper)).toBeNull()
  })
})

describe('ChatConversation dispatch card', () => {
  beforeEach(() => setActivePinia(createPinia()))

  const withSubagent = (instance: Partial<AgentInstance>) => {
    const store = useAgentStore()
    store.instances = [taskInstance(instance)]
    const reply: AIMessage = {
      ...assistant('On it.'),
      dispatchedTasks: [{ conversationId: 7, title: 'Contact page' }],
    }
    return mount(ChatConversation, { props: { messages: [user('hi'), reply] } })
  }

  const JOB = 'Adding a contact page so customers can get in touch with you.'

  it('shows the thread as a slim card: its title and Working while it works', () => {
    const wrapper = withSubagent({
      isProcessing: true,
      title: 'Contact page',
      brief: JOB,
      lastMessagePreview: 'Reading the router…',
    })

    const card = wrapper.find('.dispatch-card')
    expect(card.classes()).toContain('thread-card--working')
    expect(card.get('.thread-card__title').text()).toBe('Contact page')
    expect(card.get('.thread-card__status').text()).toBe('Working')
    // The description waits in the dropdown, and mid-run chatter is never it.
    expect(card.find('.thread-card__details').exists()).toBe(false)
    expect(card.text()).not.toContain('Reading the router…')
  })

  it('retries a failed thread from its card', async () => {
    const wrapper = withSubagent({ reviewStatus: 'failed', brief: JOB })
    const store = useAgentStore()
    const retry = vi.spyOn(store, 'retryTask').mockImplementation(() => {})

    await wrapper.get('.dispatch-card .thread-card__action').trigger('click')

    expect(retry).toHaveBeenCalledWith(7)
  })

  it('lets the user discard a failed thread from its card', async () => {
    const wrapper = withSubagent({ reviewStatus: 'failed', brief: JOB })
    const store = useAgentStore()
    const dismiss = vi.spyOn(store, 'dismissTaskInstance').mockResolvedValue()

    await wrapper.get('.dispatch-card .thread-card__toggle').trigger('click')
    await wrapper.get('.dispatch-card .thread-card__discard').trigger('click')

    expect(dismiss).toHaveBeenCalledWith('inst-1')
  })

  it('names the card from the transcript when the store has no instance yet', () => {
    // A reloaded transcript renders its cards before the instances load.
    const store = useAgentStore()
    store.instances = []
    const reply: AIMessage = {
      ...assistant('On it.'),
      dispatchedTasks: [{ conversationId: 7, title: 'Contact page' }],
    }
    const wrapper = mount(ChatConversation, { props: { messages: [user('hi'), reply] } })

    const card = wrapper.find('.dispatch-card')
    expect(card.text()).toContain('Contact page')
    expect(card.text()).toContain('Working')
  })
})

describe('ChatConversation session breaks', () => {
  beforeEach(() => setActivePinia(createPinia()))

  const at = (role: 'user' | 'assistant', id: string, timestamp: string): AIMessage =>
    ({ role, content: id, timestamp, id })

  it('opens with the time the sitting started, and marks each return after a break', () => {
    const wrapper = mount(ChatConversation, {
      props: {
        messages: [
          at('user', 'm1', '2026-01-01T10:00:00Z'),
          at('assistant', 'm2', '2026-01-01T10:01:00Z'),
          // 20 minutes later: same sitting
          at('user', 'm3', '2026-01-01T10:21:00Z'),
          // Back two hours later: a new sitting
          at('user', 'm4', '2026-01-01T12:30:00Z'),
          at('assistant', 'm5', '2026-01-01T12:31:00Z'),
        ],
      },
    })

    const breaks = wrapper.findAll('.session-break')
    expect(breaks).toHaveLength(2)
    expect(breaks.map(b => b.find('time').attributes('datetime')))
      .toEqual(['2026-01-01T10:00:00.000Z', '2026-01-01T12:30:00.000Z'])
  })
})

describe('ChatConversation hand-back note', () => {
  beforeEach(() => setActivePinia(createPinia()))

  const NOTE = 'Running in the background — go ahead and send your next message.'

  /** A thread with one hand-off per instance, each on its own reply, oldest
   *  first — the shape a user gets by asking for two things in a row. */
  const withDispatches = (...instances: Partial<AgentInstance>[]) => {
    const store = useAgentStore()
    store.instances = instances.map((instance, i) =>
      taskInstance({ id: `inst-${i + 1}`, conversationId: 7 + i, ...instance })
    )
    const messages: AIMessage[] = [user('hi')]
    store.instances.forEach((instance) => {
      messages.push({
        ...assistant('On it.'),
        id: `a-${instance.conversationId}`,
        dispatchedTasks: [
          { conversationId: instance.conversationId!, title: 'Contact page' },
        ],
      })
    })
    return mount(ChatConversation, { props: { messages } })
  }

  it('tells the user they are free to keep going while a subagent works', () => {
    // The card says a subagent is on it. That is only half the news — the
    // other half is that nobody has to sit and watch it, which is the part a
    // non-technical user has no way to guess.
    const wrapper = withDispatches({ isProcessing: true })

    expect(wrapper.find('.handback').text()).toBe(NOTE)
  })

  it('says it from the moment the work is handed over', () => {
    // Between the dispatch and the run firing is exactly when someone is
    // deciding whether they are allowed to type again.
    const wrapper = withDispatches({ reviewStatus: 'active' })

    expect(wrapper.find('.handback').exists()).toBe(true)
  })

  it('takes the note away once the work has landed', () => {
    // "Running in the background" under a green finished card is a lie, and
    // an invitation the user has already accepted is clutter.
    const wrapper = withDispatches({
      reviewStatus: 'accepted',
      lastAssistantSummary: 'Your contact page is live.',
    })

    expect(wrapper.find('.handback').exists()).toBe(false)
  })

  it('stays quiet while a subagent is waiting on an answer', () => {
    // The check-in queue is asking them for something. Telling them to go
    // send a different message is the wrong thing to say next to it.
    const wrapper = withDispatches({ reviewStatus: 'input' })

    expect(wrapper.find('.handback').exists()).toBe(false)
  })

  it('says it once, under the newest hand-off', () => {
    // Two subagents running is not two invitations to keep going — a line
    // repeated down the thread stops reading as information.
    const wrapper = withDispatches(
      { isProcessing: true },
      { isProcessing: true },
    )

    expect(wrapper.findAll('.handback')).toHaveLength(1)
    const replies = wrapper.findAll('.assistant-response')
    expect(replies[replies.length - 1]!.find('.handback').exists()).toBe(true)
  })

  it('never dangles on an older hand-off after a newer one has landed', () => {
    // The note answers "what happens now?" for the thing just handed over, so
    // it lives at the bottom of the thread or nowhere. A run stranded by a
    // reload stays "starting" forever, and hunting backwards for any live
    // subagent would leave this line parked under it halfway up the scroll.
    const wrapper = withDispatches(
      { isProcessing: true },
      { reviewStatus: 'accepted', lastAssistantSummary: 'Done.' },
    )

    expect(wrapper.find('.handback').exists()).toBe(false)
  })

  it('says nothing in a thread that never handed anything over', () => {
    const wrapper = mount(ChatConversation, {
      props: { messages: [user('what colour is my heading?'), assistant('Navy.')] },
    })

    expect(wrapper.find('.handback').exists()).toBe(false)
  })
})

describe('ChatConversation questions with choices', () => {
  beforeEach(() => setActivePinia(createPinia()))

  const question = (): AIMessage => ({
    ...assistant('Pickup or delivery?'),
    question: { options: ['Pickup only', 'Pickup and delivery'] },
  })

  it('lets the newest question be answered with one tap', async () => {
    const wrapper = mount(ChatConversation, { props: { messages: [user('Add ordering'), question()] } })
    const option = wrapper.findAll('.question-option').find(b => b.text() === 'Pickup only')!

    await option.trigger('click')
    expect(wrapper.emitted('answer')).toEqual([['Pickup only']])
  })

  it('shows an answered question as settled, with the pick marked', () => {
    const answered = { ...user('Pickup and delivery'), id: 'u2' }
    const wrapper = mount(ChatConversation, {
      props: { messages: [user('Add ordering'), question(), answered] },
    })
    const options = wrapper.findAll('.question-option')
    expect(options.every(b => b.attributes('disabled') !== undefined)).toBe(true)
    expect(wrapper.find('.question-option--picked').text()).toBe('Pickup and delivery')
  })

  it('cannot be answered while the agent is working', () => {
    const wrapper = mount(ChatConversation, {
      props: { messages: [user('Add ordering'), question()], isProcessing: true },
    })
    expect(wrapper.findAll('.question-option').every(b => b.attributes('disabled') !== undefined)).toBe(true)
  })
})

describe('ChatConversation reply footer', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('does not show how many tokens a reply used', () => {
    const reply = { ...assistant('Done.'), usage: { inputTokens: 9000, outputTokens: 1200 } } as AIMessage
    const wrapper = mount(ChatConversation, { props: { messages: [user('hi'), reply] } })
    expect(wrapper.text()).not.toMatch(/tokens/i)
  })
})

describe('ChatConversation rail', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it("shows the coordinator's replies as grey bubbles on the left, with no avatar or name", () => {
    const wrapper = mount(ChatConversation, { props: { messages: [user('hi'), assistant('Hello.')] } })
    const reply = wrapper.find('.assistant-response')
    expect(reply.classes()).not.toContain('rail-entry')
    const bubble = reply.find('.message-bubble')
    expect(bubble.classes()).toContain('message-bubble--theirs')
    expect(bubble.classes()).toContain('self-start')
    expect(bubble.text()).toBe('Hello.')
    expect(reply.find('.rail-node').exists()).toBe(false)
    expect(reply.find('.rail-name').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('Coordinator')
    const mine = wrapper.find('.user-bubble')
    expect(mine.text()).toBe('hi')
    expect(mine.classes()).toContain('message-bubble--mine')
    expect(mine.classes()).toContain('self-end')
  })

  it("keeps a thread's card under the coordinator's bubble, outside it", () => {
    const reply = { ...assistant('Starting on that.'), dispatchedTasks: [{ conversationId: 7, title: 'Add a menu page' }] } as AIMessage
    const wrapper = mount(ChatConversation, { props: { messages: [user('Add a menu'), reply] } })
    const row = wrapper.find('.assistant-response')
    expect(row.find('.message-bubble').text()).toBe('Starting on that.')
    expect(row.find('.message-bubble .dispatch-list').exists()).toBe(false)
    expect(row.find('.dispatch-list').exists()).toBe(true)
  })

  it('shows what the coordinator is doing as a typing bubble on its side', () => {
    const wrapper = mount(ChatConversation, {
      props: { messages: [user('hi')], isProcessing: true, statusText: 'Looking through your app…' },
    })
    const typing = wrapper.find('.agent-typing')
    expect(typing.classes()).toContain('message-bubble--theirs')
    expect(typing.text()).toBe('Looking through your app…')
  })

  it("sets the user's own words in their own coloured bubble, apart from everything reported back", () => {
    const wrapper = mount(ChatConversation, { props: { messages: [user('hi')] } })
    const bubble = wrapper.find('.user-bubble')
    expect(bubble.classes()).toContain('message-bubble--mine')
    expect(bubble.classes()).not.toContain('message-bubble--theirs')
  })

  it("opens a thread on the coordinator's brief, then shows the thread's replies as bubbles", () => {
    const wrapper = mount(ChatConversation, {
      props: {
        messages: [user('Build a booking page.'), assistant('On it.'), { ...user('Tue to Sat'), id: 'u2' }],
        agentKind: 'thread',
      },
    })
    // The brief is the coordinator's words, centred, not a bubble on the user's side
    expect(wrapper.find('.brief-row .brief-label').text()).toBe('From the coordinator')
    expect(wrapper.find('.brief-row .brief-text').text()).toBe('Build a booking page.')
    expect(wrapper.find('.brief-row .message-bubble').exists()).toBe(false)
    // Only the opening message is the brief; later ones are the user steering
    expect(wrapper.findAll('.user-bubble').map(b => b.text())).toEqual(['Tue to Sat'])
    expect(wrapper.find('.user-bubble').classes()).toContain('message-bubble--mine')
    // The thread speaks in a bubble on the left, with no avatar or name
    const bubble = wrapper.find('.assistant-response .message-bubble')
    expect(bubble.classes()).toContain('message-bubble--theirs')
    expect(bubble.text()).toBe('On it.')
    expect(wrapper.find('.rail-node').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('Thread')
  })

  it('lights an unanswered question amber, and lets it settle once answered', () => {
    const question = { ...assistant('Pickup or delivery?'), question: { options: ['Pickup only'] } }
    const waiting = mount(ChatConversation, { props: { messages: [user('Add ordering'), question] } })
    expect(waiting.find('.message-asking .message-bubble').text()).toBe('Pickup or delivery?')
    expect(waiting.find('.rail-tag').text()).toBe('Needs your answer')

    const answered = mount(ChatConversation, {
      props: { messages: [user('Add ordering'), question, { ...user('Pickup only'), id: 'u2' }] },
    })
    expect(answered.find('.message-asking').exists()).toBe(false)
    expect(answered.find('.rail-tag').exists()).toBe(false)
  })

  it("asks a thread's question in a bubble, with the same orange chip", () => {
    const question = { ...assistant('Pickup or delivery?'), question: { options: ['Pickup only'] } }
    const waiting = mount(ChatConversation, {
      props: { messages: [user('Add ordering'), question], agentKind: 'thread' },
    })
    expect(waiting.find('.message-asking .message-bubble').text()).toBe('Pickup or delivery?')
    expect(waiting.find('.message-asking .rail-tag').text()).toBe('Needs your answer')
  })

  it("keeps a thread's steps and what it changed outside its bubble", () => {
    const reply = {
      ...assistant('Your booking page is ready.'),
      activity: [{ name: 'edit_file', label: 'Updated your home page', page: 'home' }],
      filesChanged: ['frontend/src/pages/Home.tsx'],
    } as AIMessage
    const wrapper = mount(ChatConversation, {
      props: { messages: [user('Build a booking page.'), reply], agentKind: 'thread' },
    })
    const row = wrapper.find('.assistant-response')
    expect(row.find('.message-bubble').text()).toBe('Your booking page is ready.')
    expect(row.find('.message-bubble .changed-files').exists()).toBe(false)
    expect(row.find('.changed-files').exists()).toBe(true)
  })

})

describe('ChatConversation keeps the newest message in view', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('re-pins to the bottom when the viewport shrinks under it', async () => {
    // The threads queue docking above the composer shrinks the transcript
    // without any scroll event; the question at the bottom must stay visible.
    let onResize: (() => void) | null = null
    vi.stubGlobal('ResizeObserver', class {
      constructor(cb: () => void) { onResize = cb }
      observe() {}
      unobserve() {}
      disconnect() {}
    })
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => { cb(0); return 1 })
    const wrapper = mount(ChatConversation, {
      props: { messages: [user('hi'), assistant('Which color?')] },
      attachTo: document.body,
    })
    const el = wrapper.find('.iw-scroll').element as HTMLElement
    Object.defineProperty(el, 'scrollHeight', { configurable: true, value: 900 })
    el.scrollTop = 0

    onResize!()

    expect(el.scrollTop).toBe(900)
    wrapper.unmount()
    vi.unstubAllGlobals()
  })

  /** A transcript with a real-looking scroll box: 2000px of messages in a
   *  500px window, a scrollTo spy, and a handle on the size observer. */
  function mountScrollable(messages: AIMessage[], isProcessing = false) {
    let onResize: (() => void) | null = null
    const observed: Element[] = []
    vi.stubGlobal('ResizeObserver', class {
      constructor(cb: () => void) { onResize = cb }
      observe(target: Element) { observed.push(target) }
      unobserve() {}
      disconnect() {}
    })
    vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => { cb(0); return 1 })
    const wrapper = mount(ChatConversation, {
      props: { messages, isProcessing },
      attachTo: document.body,
    })
    const el = wrapper.find('.iw-scroll').element as HTMLElement
    Object.defineProperty(el, 'scrollHeight', { configurable: true, value: 2000 })
    Object.defineProperty(el, 'clientHeight', { configurable: true, value: 500 })
    const scrollTo = vi.fn()
    ;(el as any).scrollTo = scrollTo
    return { wrapper, el, scrollTo, observed, resize: () => onResize!() }
  }

  const scrollEvent = (el: HTMLElement, top: number) => {
    el.scrollTop = top
    el.dispatchEvent(new Event('scroll'))
  }

  it('watches the transcript growing, not just the window around it', async () => {
    // A thread card or a font settling in after the jump makes the list
    // taller without resizing the scroll box; that used to strand the newest
    // message under the composer.
    const { wrapper, el, scrollTo, observed, resize } = mountScrollable([user('hi'), assistant('Done.')])
    await wrapper.vm.$nextTick()
    expect(observed).toContain(el)
    expect(observed.some(t => t !== el && el.contains(t))).toBe(true)

    scrollTo.mockClear()
    resize()
    expect(scrollTo).toHaveBeenLastCalledWith({ top: 2000, behavior: 'auto' })
    wrapper.unmount()
    vi.unstubAllGlobals()
  })

  it('jumps straight to the end when the history loads in', async () => {
    const { wrapper, scrollTo } = mountScrollable([])
    scrollTo.mockClear()
    await wrapper.setProps({ messages: [user('hi'), assistant('Done.')] })
    await wrapper.vm.$nextTick()
    expect(scrollTo).toHaveBeenCalledWith({ top: 2000, behavior: 'auto' })
    expect(scrollTo).not.toHaveBeenCalledWith(expect.objectContaining({ behavior: 'smooth' }))
    wrapper.unmount()
    vi.unstubAllGlobals()
  })

  it('does not let its own glide to the bottom unpin the transcript', async () => {
    const { wrapper, el, scrollTo, resize } = mountScrollable([user('hi'), assistant('Done.')])
    await wrapper.vm.$nextTick()
    scrollEvent(el, 1500) // at the bottom
    await wrapper.setProps({ messages: [user('hi'), assistant('Done.'), { ...assistant('One more thing.'), id: 'a2' }] })
    await wrapper.vm.$nextTick()
    expect(scrollTo).toHaveBeenLastCalledWith({ top: 2000, behavior: 'smooth' })

    // Partway through the glide: far from the bottom, but not the user's doing.
    scrollEvent(el, 900)
    scrollTo.mockClear()
    resize()
    expect(scrollTo).toHaveBeenLastCalledWith({ top: 2000, behavior: 'auto' })
    wrapper.unmount()
    vi.unstubAllGlobals()
  })

  it('stops following once the user scrolls up, and holds still under a finger', async () => {
    const { wrapper, el, scrollTo, resize } = mountScrollable([user('hi'), assistant('Done.')], true)
    await wrapper.vm.$nextTick()
    el.dispatchEvent(new Event('touchstart'))
    scrollTo.mockClear()
    // A streaming delta while the finger is down must not yank the list.
    resize()
    expect(scrollTo).not.toHaveBeenCalled()

    scrollEvent(el, 600) // dragged up to read
    el.dispatchEvent(new Event('touchend'))
    resize()
    expect(scrollTo).not.toHaveBeenCalled()
    wrapper.unmount()
    vi.unstubAllGlobals()
  })
})

describe('ChatConversation app errors', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('shows errors the app sent the coordinator as the app speaking, not as the user', () => {
    const message: AIMessage = {
      ...user(
        '[App error] The app reported these errors, and no thread changed that part of it just now. '
        + 'Get them fixed.\nThe text between the fences was captured from the running app.\n'
        + '"""\nTypeError: x is undefined\n"""'
      ),
      appError: true,
    }
    const wrapper = mount(ChatConversation, {
      props: { messages: [message], agentKind: 'coordinator' },
    })
    const row = wrapper.find('[data-testid="app-error-message"]')
    expect(row.text()).toContain('Your app reported an error')
    expect(row.text()).toContain('TypeError: x is undefined')
    expect(row.text()).not.toContain('[App error]')
    expect(wrapper.find('.user-bubble').exists()).toBe(false)
  })
})
