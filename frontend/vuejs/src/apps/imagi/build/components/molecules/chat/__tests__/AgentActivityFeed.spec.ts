import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import AgentActivityFeed from '../AgentActivityFeed.vue'
import type { AgentActivityStep } from '@/apps/imagi/build/types/services'

const STEPS: AgentActivityStep[] = [
  { name: 'read_file', label: 'Read a file' },
  { name: 'edit_file', label: 'Updated a file' },
]

describe('AgentActivityFeed', () => {
  it('shows live steps in the agent\'s bubble', () => {
    const feed = mount(AgentActivityFeed, { props: { steps: STEPS, streaming: true } })
    expect(feed.find('.message-bubble--theirs').exists()).toBe(true)
    expect(feed.findAll('li').length).toBeGreaterThan(0)
  })

  it('folds to one plain line once the run is over, and opens from it', async () => {
    const feed = mount(AgentActivityFeed, { props: { steps: STEPS } })
    expect(feed.find('.message-bubble').exists()).toBe(false)
    const fold = feed.get('button')
    expect(fold.text()).toMatch(/^Finished in \d steps?$/)
    expect(fold.attributes('aria-expanded')).toBe('false')
    await fold.trigger('click')
    expect(fold.text()).toBe('Hide the steps')
    expect(feed.findAll('li').length).toBeGreaterThan(0)
  })

  it('shows nothing when there are no steps', () => {
    const feed = mount(AgentActivityFeed, { props: { steps: [], streaming: true } })
    expect(feed.find('.message-bubble').exists()).toBe(false)
  })
})
