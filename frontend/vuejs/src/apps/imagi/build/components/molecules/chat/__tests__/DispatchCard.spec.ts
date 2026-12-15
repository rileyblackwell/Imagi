import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import { threadArt } from '@/apps/imagi/build/utils/threadArt'
import DispatchCard from '../DispatchCard.vue'
import type { AgentInstance } from '@/apps/imagi/build/types/services'

let nextId = 1

function makeTask(overrides: Partial<AgentInstance> = {}): AgentInstance {
  return {
    id: `inst-${nextId++}`,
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
    brief: 'Adding a contact page so customers can reach you.',
    overview: '',
    messagesLoaded: true,
    hasUnread: false,
    queuedPrompt: null,
    ...overrides,
  }
}

const mountCard = (instance: AgentInstance | null) =>
  mount(DispatchCard, { props: { title: 'Add a contact page', instance } })

const statusOf = (wrapper: ReturnType<typeof mountCard>) =>
  wrapper.find('.dispatch-card__status').text()

/** Open the card. Closed is the resting state, so anything that reads the
 *  summary has to ask for it the way a user would. */
const opened = async (wrapper: ReturnType<typeof mountCard>) => {
  const toggle = wrapper.find('.dispatch-card__toggle')
  if (toggle.exists()) await toggle.trigger('click')
  return wrapper
}

/** The summary as a reader sees it: mount, open, read. */
const summaryOf = async (instance: AgentInstance) =>
  (await opened(mountCard(instance))).find('.dispatch-card__result').text()

describe('DispatchCard', () => {
  it('reports a run that died instead of saying it is starting', async () => {
    // The bug this covers: a failed task's status had no case of its own, so
    // the card fell through to the dispatched-but-not-started branch and read
    // "Starting…" forever — for a subagent that had already stopped.
    const task = makeTask({
      reviewStatus: 'failed',
      lastMessagePreview: 'I started on the contact form and',
    })
    const wrapper = mountCard(task)

    expect(statusOf(wrapper)).toBe('Waiting')
    expect(wrapper.classes()).toContain('dispatch-card--asking')
    // What it managed to say before it died is still worth showing.
    expect(await summaryOf(task)).toBe('I started on the contact form and')
  })

  it('shows a finished subagent its whole sign-off, every sentence of it', async () => {
    // The sign-off is a four-to-six-sentence paragraph written for the owner,
    // and this card is the only place most of them read it. Anything that
    // renders the clipped list-row preview instead drops the end of it.
    const signOff =
      'Your contact page now has a form people can fill in without leaving ' +
      'the site. It asks for a name, an email address and a message, and it ' +
      'tells someone right away if they have missed one. Your phone number ' +
      'and address sit next to the form so people can pick whichever suits ' +
      'them. The whole page reads clearly on a phone. Messages come to the ' +
      'email address in your settings, so change that if it is the wrong one.'
    const task = makeTask({
      reviewStatus: 'accepted',
      lastAssistantSummary: signOff,
      lastMessagePreview: 'Your contact page now has a form people can',
    })

    expect(statusOf(mountCard(task))).toBe('Finished')
    expect(await summaryOf(task)).toBe(signOff)
  })

  it('shows a stopped run its whole last words too', async () => {
    // Same reason as a finished one: the half-finished account of what did
    // and did not land is exactly the part a clipped preview cuts off.
    const summary = await summaryOf(makeTask({
      reviewStatus: 'failed',
      lastAssistantSummary: 'I got the form onto the page, but the address block is still missing.',
      lastMessagePreview: 'I got the form onto the page, but',
    }))

    expect(summary)
      .toBe('I got the form onto the page, but the address block is still missing.')
  })

  it('never leaves a complete card with nothing under it', async () => {
    // "Thread complete" over an empty space says nothing about the app. A
    // run that signed off with no words at all still owes the owner a line.
    for (const reviewStatus of ['accepted', 'ready'] as const) {
      expect(await summaryOf(makeTask({ reviewStatus })))
        .toBe('It finished without saying what it changed — open it to see the work.')
    }
  })

  it('offers a stopped subagent another go, and only a stopped one', async () => {
    // A run that died is never retried on its own — a failure that quietly
    // restarts itself is a loop — so the card carries the decision. Outside
    // the fold: a run that stopped before saying anything still has to be
    // retryable from the card at rest.
    const wrapper = mountCard(makeTask({ reviewStatus: 'failed' }))
    const retry = wrapper.findAll('button').find(b => b.text().trim() === 'Try again')

    expect(retry).toBeDefined()
    await retry!.trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)
    await wrapper.find('.dispatch-card__discard').trigger('click')
    expect(wrapper.emitted('dismiss')).toHaveLength(1)

    for (const instance of [
      makeTask({ reviewStatus: 'active' }),
      makeTask({ reviewStatus: 'active', isProcessing: true }),
      makeTask({ reviewStatus: 'failed', isProcessing: true }),
      makeTask({ reviewStatus: 'accepted' }),
      makeTask({ reviewStatus: 'input' }),
      null,
    ]) {
      expect(mountCard(instance).text()).not.toContain('Try again')
    }
  })

  it('says what a silent stop meant for the app', async () => {
    // A run that died before its first words still owes the owner a line:
    // "stopped" over an empty space says nothing about their app.
    expect(await summaryOf(makeTask({ reviewStatus: 'failed' })))
      .toBe('It stopped before it could say anything. Nothing it started has been added to the app.')
  })

  it('still names the job it was given', () => {
    const wrapper = mountCard(makeTask({ reviewStatus: 'failed' }))
    expect(wrapper.find('.dispatch-card__job').text())
      .toBe('Adding a contact page so customers can reach you.')
  })

  it('shows a live run as working whatever its stored status', () => {
    const wrapper = mountCard(makeTask({ reviewStatus: 'failed', isProcessing: true }))
    expect(statusOf(wrapper)).toBe('Working')
  })

  it('tells the owner what a working subagent is doing', async () => {
    // The state line says it is working; the overview says at what — three
    // to five plain sentences the lead wrote at dispatch, shown whole.
    const overview =
      "I'm adding a contact page with a form people can fill in without " +
      'leaving your site. It will ask for a name, an email address and a ' +
      'message, and point out anything they have missed. Your phone number ' +
      'and address will sit next to the form so people can pick whichever ' +
      'suits them.'
    const task = makeTask({ isProcessing: true, overview })
    const wrapper = await opened(mountCard(task))

    expect(statusOf(wrapper)).toBe('Working')
    expect(wrapper.find('.dispatch-card__result').text()).toBe(overview)
    // The job line stays above it: the overview describes the job, it does
    // not replace its name.
    expect(wrapper.find('.dispatch-card__job').text())
      .toBe('Adding a contact page so customers can reach you.')
  })

  it('shows the overview from the moment the dispatch is staged', async () => {
    // The lead wrote it before the run fired, so there is no reason for the
    // card to have nothing behind it until then.
    const task = makeTask({
      reviewStatus: 'active',
      overview: "I'm adding a contact page with a form people can fill in.",
    })

    expect(statusOf(mountCard(task))).toBe('Working')
    expect(await summaryOf(task))
      .toBe("I'm adding a contact page with a form people can fill in.")
  })

  it('swaps the overview for the sign-off once the work lands', async () => {
    // What it was going to do is superseded by what it did — one paragraph
    // under the job, never both.
    const wrapper = await opened(mountCard(makeTask({
      reviewStatus: 'accepted',
      overview: "I'm adding a contact page with a form people can fill in.",
      lastAssistantSummary: 'Your contact page is live, with a form people can fill in.',
    })))

    expect(wrapper.find('.dispatch-card__result').text())
      .toBe('Your contact page is live, with a form people can fill in.')
    expect(wrapper.text()).not.toContain("I'm adding a contact page")
  })

  it('keeps a starting reading for a dispatch whose run has not fired', () => {
    expect(statusOf(mountCard(makeTask({ reviewStatus: 'active' }))))
      .toBe('Working')
    expect(statusOf(mountCard(null))).toBe('Working')
  })

  it('says a finished subagent already put its work in the app', () => {
    // The card is the whole of what the main thread says about this subagent,
    // so the moment it lands it has to read as landed — not as an offer the
    // user still has to accept.
    const wrapper = mountCard(makeTask({
      reviewStatus: 'accepted',
      lastAssistantSummary: 'Your contact page is live.',
    }))

    expect(statusOf(wrapper)).toBe('Finished')
    expect(wrapper.classes()).toContain('dispatch-card--done')
    expect(wrapper.text()).not.toContain('waiting on you')
  })

  it('marks a parallel take as one option among several', () => {
    // 'ready' is the one state left where finished work waits on the user,
    // and only because they asked to compare versions.
    expect(statusOf(mountCard(makeTask({ reviewStatus: 'ready' }))))
      .toBe('Waiting')
  })
})

describe('DispatchCard disclosure', () => {
  const OVERVIEW =
    "I'm adding a contact page with a form people can fill in without " +
    'leaving your site. It will ask for a name, an email address and a message.'

  it('starts folded, showing the state and the job and nothing else', () => {
    // Two lines answer "is it done yet?", which is what nearly every glance
    // at this card is asking. Several sentences per subagent, stacked down a
    // thread, is a wall to scroll rather than a record to read.
    const wrapper = mountCard(makeTask({ isProcessing: true, overview: OVERVIEW }))

    expect(wrapper.find('.dispatch-card__result').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('a form people can fill in')
    // What is left is still the whole answer to the question being asked.
    expect(statusOf(wrapper)).toBe('Working')
    expect(wrapper.find('.dispatch-card__job').text())
      .toBe('Adding a contact page so customers can reach you.')
    // And it says there is more behind it.
    expect(wrapper.find('.dispatch-card__caret').exists()).toBe(true)
  })

  it('opens on a click and folds away again on the next one', async () => {
    const wrapper = mountCard(makeTask({ isProcessing: true, overview: OVERVIEW }))
    const toggle = wrapper.find('.dispatch-card__toggle')

    await toggle.trigger('click')
    expect(wrapper.find('.dispatch-card__result').text()).toBe(OVERVIEW)

    await toggle.trigger('click')
    expect(wrapper.find('.dispatch-card__result').exists()).toBe(false)
  })

  it('says which way it is going, out loud', async () => {
    const wrapper = mountCard(makeTask({ isProcessing: true, overview: OVERVIEW }))
    const toggle = wrapper.find('.dispatch-card__toggle')

    expect(toggle.attributes('aria-expanded')).toBe('false')
    await toggle.trigger('click')
    expect(toggle.attributes('aria-expanded')).toBe('true')
    // The panel it opens is the one it claims to control.
    expect(wrapper.find(`#${toggle.attributes('aria-controls')}`).exists()).toBe(true)
  })

  it('says in words which way the fold goes', async () => {
    const wrapper = mountCard(makeTask({ isProcessing: true, overview: OVERVIEW }))
    const toggle = wrapper.find('.dispatch-card__toggle')

    expect(toggle.text()).toBe('Details')
    await toggle.trigger('click')
    expect(wrapper.find('.dispatch-card__toggle').text()).toBe('Hide details')
  })

  it('shows a stopped run what happened without a fold', () => {
    // Try again takes the fold's place on a stopped card, and the reader
    // needs both the way back and what did and did not land.
    const wrapper = mountCard(makeTask({
      reviewStatus: 'failed',
      lastAssistantSummary: 'I got partway and stopped.',
    }))

    expect(wrapper.find('.dispatch-card__toggle').exists()).toBe(false)
    expect(wrapper.find('.dispatch-card__result').text()).toBe('I got partway and stopped.')
  })

  it('stays open through the flip to complete', async () => {
    // Someone who opened a card to watch a job is not asking to be shut out
    // of it the moment the work lands — that is the sentence they were
    // waiting for.
    const wrapper = mountCard(makeTask({ isProcessing: true, overview: OVERVIEW }))
    await wrapper.find('.dispatch-card__toggle').trigger('click')

    await wrapper.setProps({
      instance: makeTask({
        reviewStatus: 'accepted',
        overview: OVERVIEW,
        lastAssistantSummary: 'Your contact page is live.',
      }),
    })

    expect(statusOf(wrapper)).toBe('Finished')
    expect(wrapper.find('.dispatch-card__result').text()).toBe('Your contact page is live.')
  })

  it('offers nothing to open when the run has said nothing', () => {
    // A discarded card, or a dispatch that carried no overview: the state and
    // the job are the whole of it, and a fold promising more would be a lie.
    for (const instance of [
      makeTask({ reviewStatus: 'dismissed' }),
      makeTask({ isProcessing: true, overview: '' }),
    ]) {
      expect(mountCard(instance).find('.dispatch-card__toggle').exists()).toBe(false)
    }
  })

  it('goes to the thread from every card that reports on one', async () => {
    // Working, finished or stopped, the way in is the same button in the
    // same place, at rest — not hidden inside the fold.
    for (const instance of [
      makeTask({ isProcessing: true, overview: OVERVIEW }),
      makeTask({ reviewStatus: 'accepted', lastAssistantSummary: 'Done.' }),
      makeTask({ reviewStatus: 'failed' }),
      null,
    ]) {
      const wrapper = mountCard(instance)
      const go = wrapper.find('.dispatch-card__go')
      expect(go.text()).toBe('Go to thread')
      await go.trigger('click')
      expect(wrapper.emitted('open')).toHaveLength(1)
    }
    expect(mountCard(makeTask({ isProcessing: true })).text()).not.toContain('step by step')
  })

  it('does not wander off to the thread when the card is opened', async () => {
    const wrapper = mountCard(makeTask({ isProcessing: true, overview: OVERVIEW }))

    await wrapper.find('.dispatch-card__toggle').trigger('click')

    expect(wrapper.emitted('open')).toBeUndefined()
  })
})

describe('DispatchCard question', () => {
  const QUESTION = 'Should the reviews come from your Google listing, or would you rather type them in?'
  const asking = () => makeTask({ reviewStatus: 'input', lastAssistantSummary: QUESTION })

  it('shows the question whole and points to the queue, where it is answered', () => {
    // Every open question waits in one queue above the coordinator's
    // composer; the card is its history, with the way into the thread.
    const wrapper = mountCard(asking())

    expect(statusOf(wrapper)).toBe('Waiting')
    expect(wrapper.find('.dispatch-card__question').text()).toBe(QUESTION)
    expect(wrapper.find('.dispatch-card__hint').text()).toBe('Answer it in the queue below.')
    expect(wrapper.find('textarea').exists()).toBe(false)
    expect(wrapper.find('.dispatch-card__go').exists()).toBe(true)
    expect(wrapper.find('.dispatch-card__toggle').exists()).toBe(false)
  })

  it('goes back to reporting once the thread picks the job up again', async () => {
    const wrapper = mountCard(asking())
    await wrapper.setProps({ instance: makeTask({ reviewStatus: 'active', isProcessing: true }) })

    expect(wrapper.find('.dispatch-card__question').exists()).toBe(false)
    expect(wrapper.find('.dispatch-card__go').exists()).toBe(true)
  })
})

describe('DispatchCard on the schedule', () => {
  const waitsOnMenu = {
    task_id: 1, placement: 'new' as const, queued_after: 0, forked_from: null,
    reason: 'Builds on the new menu',
  }

  it('shows a held thread as scheduled, with what it starts after and why', () => {
    const wrapper = mountCard(makeTask({
      schedule: {
        ...waitsOnMenu, status: 'waiting',
        waits_on: [{ id: 9, title: 'Adding a menu', review_status: 'active', status: 'running' }],
      },
    }))
    expect(statusOf(wrapper)).toBe('Working')
    expect(wrapper.classes()).toContain('dispatch-card--scheduled')
    expect(wrapper.find('.dispatch-card__plan').text()).toBe(
      'Starts after Adding a menu · Builds on the new menu'
    )
  })

  it('puts a thread on hold when what it waits on stopped', () => {
    const wrapper = mountCard(makeTask({
      schedule: {
        ...waitsOnMenu, status: 'blocked',
        waits_on: [{ id: 9, title: 'Adding a menu', review_status: 'failed', status: 'failed' }],
      },
    }))
    expect(statusOf(wrapper)).toBe('Waiting')
    expect(wrapper.classes()).toContain('dispatch-card--asking')
    expect(wrapper.find('.dispatch-card__plan').text()).toContain('Adding a menu stopped before finishing')
  })

  it('names the thread a fork started from once it runs', () => {
    const wrapper = mountCard(makeTask({
      isProcessing: true,
      schedule: {
        ...waitsOnMenu, status: 'running', placement: 'fork', waits_on: [],
        forked_from: { id: 4, title: 'Redesigning home', review_status: 'active' },
      },
    }))
    expect(statusOf(wrapper)).toBe('Working')
    expect(wrapper.find('.dispatch-card__plan').text()).toBe('Forked from Redesigning home')
  })
})

describe('DispatchCard in the Desk design', () => {
  it('wears its thread\'s painted colour, keyed like its tile in the tray', () => {
    const task = makeTask({ isProcessing: true })
    const mark = mountCard(task).find('.dispatch-card__mark')
    expect(mark.attributes('data-art')).toBe(threadArt(task.conversationId))
  })

  it('draws a job under way small, since the tray shows it live', () => {
    for (const instance of [makeTask({ isProcessing: true }), makeTask({ reviewStatus: 'active' })]) {
      expect(mountCard(instance).classes()).toContain('dispatch-card--compact')
    }
    for (const instance of [
      makeTask({ reviewStatus: 'accepted', lastAssistantSummary: 'Done.' }),
      makeTask({ reviewStatus: 'input', lastAssistantSummary: 'Which colour?' }),
      makeTask({ reviewStatus: 'failed' }),
    ]) {
      expect(mountCard(instance).classes()).not.toContain('dispatch-card--compact')
    }
  })

  it('puts the colour band only on a finished job', () => {
    expect(mountCard(makeTask({ reviewStatus: 'accepted', lastAssistantSummary: 'Done.' }))
      .find('.dispatch-card__band').exists()).toBe(true)
    expect(mountCard(makeTask({ isProcessing: true })).find('.dispatch-card__band').exists()).toBe(false)
  })
})
