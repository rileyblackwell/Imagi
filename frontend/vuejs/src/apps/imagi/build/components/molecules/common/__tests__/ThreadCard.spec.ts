import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ThreadCard from '../ThreadCard.vue'
import DispatchCard from '../../chat/DispatchCard.vue'
import type { AgentInstance } from '@/apps/imagi/build/types/services'

let nextId = 1

function makeTask(overrides: Partial<AgentInstance> = {}): AgentInstance {
  return {
    id: `inst-${nextId++}`,
    conversationId: nextId,
    title: 'Contact page',
    kind: 'task',
    parentId: 1,
    reviewStatus: 'active',
    variantGroup: '',
    hasWorktree: true,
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
    brief: 'Adding a contact page so customers can reach you.',
    overview: '',
    messagesLoaded: true,
    hasUnread: false,
    queuedPrompt: null,
    ...overrides,
  }
}

const mountCard = (instance: AgentInstance | null, props: Record<string, unknown> = {}) =>
  mount(ThreadCard, { props: { instance, fallbackTitle: 'Contact page', ...props } })

type Card = ReturnType<typeof mountCard>

const stateOf = (card: Card) => card.get('.thread-card__status').text()

const open = async (card: Card) => {
  await card.get('.thread-card__toggle').trigger('click')
  return card
}

const detailsOf = async (instance: AgentInstance) =>
  (await open(mountCard(instance))).get('.thread-card__description').text()

describe('ThreadCard', () => {
  describe('three states', () => {
    it('reads Working, with a spinning ring, while it runs', () => {
      const card = mountCard(makeTask({ isProcessing: true }))
      expect(stateOf(card)).toBe('Working')
      expect(card.classes()).toContain('thread-card--working')
      expect(card.find('.thread-card__spinner').exists()).toBe(true)
      expect(card.find('.thread-card__bar').exists()).toBe(false)
    })

    it('folds starting into Working', () => {
      expect(stateOf(mountCard(makeTask({ reviewStatus: 'active' })))).toBe('Working')
      // Before the store has loaded the thread at all.
      expect(stateOf(mountCard(null))).toBe('Working')
    })

    it('keeps a lined-up thread Working and says what it starts after', async () => {
      const card = mountCard(makeTask({
        schedule: { status: 'waiting', waits_on: [{ id: 41, title: 'Pricing page' }], reason: 'it links to the plans' } as any,
      }))
      expect(stateOf(card)).toBe('Working')
      await open(card)
      expect(card.get('.thread-card__plan').text()).toBe('Starts after Pricing page · it links to the plans')
    })

    it('reads Failed, with an X and Retry, when a run stopped for any reason', () => {
      const card = mountCard(makeTask({ reviewStatus: 'failed' }))
      expect(stateOf(card)).toBe('Failed')
      expect(card.classes()).toContain('thread-card--failed')
      expect(card.find('.thread-card__mark--failed').exists()).toBe(true)
      expect(card.get('.thread-card__action').text()).toBe('Retry')
    })

    it('reads Finished, with a check, once the work is in', () => {
      const card = mountCard(makeTask({ reviewStatus: 'accepted' }))
      expect(stateOf(card)).toBe('Finished')
      expect(card.find('.thread-card__mark--finished .thread-card__check').exists()).toBe(true)
      expect(card.find('.thread-card__action').exists()).toBe(false)
      expect(card.find('.thread-card__bar').exists()).toBe(false)
    })

    it('pops the check in only when a thread finishes on screen', async () => {
      // A card that mounts finished stays still, so a list of done work doesn't flicker.
      expect(mountCard(makeTask({ reviewStatus: 'accepted' })).classes()).not.toContain('thread-card--just-finished')

      const instance = makeTask({ isProcessing: true })
      const card = mountCard(instance)
      await card.setProps({ instance: { ...instance, isProcessing: false, reviewStatus: 'accepted' } })
      expect(card.classes()).toContain('thread-card--just-finished')
    })

    it('shows the state by its mark alone, keeping the word for screen readers', () => {
      for (const instance of [makeTask({ isProcessing: true }), makeTask({ reviewStatus: 'accepted' })]) {
        const card = mountCard(instance)
        expect(card.get('.thread-card__status').classes()).toContain('sr-only')
        // Nothing else to say, so no second row under the title.
        expect(card.find('.thread-card__row2').exists()).toBe(false)
      }
      expect(mountCard(makeTask({ reviewStatus: 'failed' })).find('.thread-card__row2').exists()).toBe(true)
    })

    it('shows a live run as working whatever its stored status', () => {
      expect(stateOf(mountCard(makeTask({ reviewStatus: 'failed', isProcessing: true })))).toBe('Working')
    })

    it('offers Retry only on a failed card', () => {
      for (const reviewStatus of ['active', 'input', 'ready', 'accepted', 'dismissed']) {
        expect(mountCard(makeTask({ reviewStatus: reviewStatus as AgentInstance['reviewStatus'] })).find('.thread-card__action').exists()).toBe(false)
      }
    })
  })

  describe('paused on the user', () => {
    it('stays Working and says it needs an answer, pointing to where it is answered', async () => {
      const card = mountCard(makeTask({ reviewStatus: 'input', lastAssistantSummary: 'Should the header stay sticky?' }))
      expect(stateOf(card)).toBe('Working')
      expect(card.get('.thread-card__waits').text()).toBe('Needs your answer')
      await open(card)
      expect(card.get('.thread-card__description').text()).toBe('Should the header stay sticky?')
      expect(card.get('.thread-card__hint').text()).toContain('questions above the message box')
    })

    it('swaps the turning ring for a "!" while it waits on you', () => {
      const running = mountCard(makeTask({ isProcessing: true }))
      expect(running.find('.thread-card__mark--asks').exists()).toBe(false)
      const asking = mountCard(makeTask({ reviewStatus: 'input' }))
      expect(asking.find('.thread-card__mark--asks').exists()).toBe(true)
      expect(asking.find('.thread-card__spinner').exists()).toBe(false)
    })

    it('says a thread is on hold when work it waits on failed', () => {
      const card = mountCard(makeTask({
        schedule: { status: 'blocked', waits_on: [{ id: 41, title: 'Pricing page', status: 'failed' }] } as any,
      }))
      expect(card.get('.thread-card__waits').text()).toBe('On hold')
    })
  })

  describe('the dropdown', () => {
    it('starts folded: the title and the state, nothing else', () => {
      const card = mountCard(makeTask({ isProcessing: true, overview: 'Laying out a form.' }))
      expect(card.get('.thread-card__title').text()).toBe('Contact page')
      expect(card.find('.thread-card__details').exists()).toBe(false)
      const toggle = card.get('.thread-card__toggle')
      expect(toggle.attributes('aria-expanded')).toBe('false')
      expect(toggle.attributes('aria-label')).toBe('Show details')
    })

    it('opens on a tap and folds away on the next, saying which way it goes', async () => {
      const card = mountCard(makeTask({ isProcessing: true, overview: 'Laying out a form.' }))
      const toggle = card.get('.thread-card__toggle')
      await toggle.trigger('click')
      expect(toggle.attributes('aria-expanded')).toBe('true')
      expect(toggle.attributes('aria-label')).toBe('Hide details')
      expect(toggle.attributes('aria-controls')).toBe(card.get('.thread-card__details').attributes('id'))
      await toggle.trigger('click')
      expect(card.find('.thread-card__details').exists()).toBe(false)
    })

    it('tells the owner what a working thread is doing', async () => {
      expect(await detailsOf(makeTask({ isProcessing: true, overview: 'Laying out a form.' }))).toBe('Laying out a form.')
      // No overview yet: the brief stands in.
      expect(await detailsOf(makeTask({ isProcessing: true }))).toBe('Adding a contact page so customers can reach you.')
    })

    it('shows a finished thread its whole sign-off', async () => {
      const summary = 'Added a contact page.\n\nIt has a form and your opening hours.'
      expect(await detailsOf(makeTask({ reviewStatus: 'accepted', lastAssistantSummary: summary }))).toBe(summary)
    })

    it('never leaves a finished or failed card with nothing in it', async () => {
      expect(await detailsOf(makeTask({ reviewStatus: 'accepted', brief: '' }))).toContain('finished without saying')
      expect(await detailsOf(makeTask({ reviewStatus: 'failed' }))).toContain('Nothing it started has been added')
    })

    it('stays open through the flip to finished', async () => {
      const instance = makeTask({ isProcessing: true, overview: 'Laying out a form.' })
      const card = await open(mountCard(instance))
      await card.setProps({ instance: { ...instance, isProcessing: false, reviewStatus: 'accepted', lastAssistantSummary: 'Done.' } })
      expect(card.get('.thread-card__description').text()).toBe('Done.')
    })
  })

  describe('what it does when pressed', () => {
    it('opens the thread from the card and from its title', async () => {
      const card = mountCard(makeTask({ isProcessing: true }))
      await card.trigger('click')
      await card.get('.thread-card__title').trigger('click')
      expect(card.emitted('open')).toHaveLength(2)
    })

    it('does not wander off to the thread when the dropdown is opened', async () => {
      const card = await open(mountCard(makeTask({ isProcessing: true })))
      expect(card.emitted('open')).toBeUndefined()
    })

    it('retries a failed thread and offers Discard in its dropdown', async () => {
      const card = mountCard(makeTask({ reviewStatus: 'failed' }))
      await card.get('.thread-card__action').trigger('click')
      expect(card.emitted('retry')).toHaveLength(1)
      expect(card.emitted('open')).toBeUndefined()
      await open(card)
      await card.get('.thread-card__discard').trigger('click')
      expect(card.emitted('dismiss')).toHaveLength(1)
    })
  })

  it('marks a parallel take, an unread finish and when it last moved', () => {
    const card = mountCard(makeTask({ reviewStatus: 'accepted' }), { badge: '2/3', unread: true, meta: '5 min ago' })
    expect(card.get('.thread-card__badge').text()).toBe('2/3')
    expect(card.find('.thread-card__unread').exists()).toBe(true)
    expect(card.get('.thread-card__meta').text()).toBe('5 min ago')
    // The note sits on the title's row, so the card stays one row.
    expect(card.find('.thread-card__row2').exists()).toBe(false)
  })

  it('carries no painted square', () => {
    expect(mountCard(makeTask({ reviewStatus: 'accepted' })).find('.thread-swatch').exists()).toBe(false)
  })
})

describe('DispatchCard', () => {
  it('is the same card in the coordinator chat, named from the transcript until the thread loads', async () => {
    const card = mount(DispatchCard, { props: { title: 'Contact page', instance: null } })
    expect(card.classes()).toContain('thread-card')
    expect(card.get('.thread-card__title').text()).toBe('Contact page')
    await card.trigger('click')
    expect(card.emitted('open')).toHaveLength(1)
  })
})
