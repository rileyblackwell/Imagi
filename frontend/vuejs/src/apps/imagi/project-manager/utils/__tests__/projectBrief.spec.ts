import { describe, it, expect } from 'vitest'
import {
  briefFromIdea,
  composeRunNeeds,
  emptyRunNeeds,
  previewTextFor,
} from '../projectBrief'

describe('projectBrief', () => {
  it('previews the first sentence of what the app is, cut short', () => {
    expect(previewTextFor('  A stock tracker. With charts. ')).toBe('A stock tracker.')
    expect(previewTextFor('')).toBe('')
    expect(previewTextFor(undefined)).toBe('')
    const long = previewTextFor('a'.repeat(200))
    expect(long).toHaveLength(110)
    expect(long.endsWith('…')).toBe(true)
  })
})

describe('briefFromIdea', () => {
  const DOGS = 'A booking site for my dog-grooming studio'

  it('keeps the whole idea, trimmed, as what the app is', () => {
    expect(briefFromIdea('')).toEqual({ name: '', description: '' })
    const idea = `${DOGS}. People book online.\n- pick a time\n- pay a deposit`
    expect(briefFromIdea(`  ${idea} `)).toEqual({ name: '', description: idea })
  })

  it.each([
    ['An app called Little Loaf that takes bread orders', 'Little Loaf'],
    ['An app named "tide" for surfers', 'tide'],
    ["A tracker called Mo's Gym. People log sets.", "Mo's Gym"],
    ['A game called whatever you like', ''],
    ['An app called "a/b" for tests', ''],
  ])('reads a name only when one is clearly given: %j', (idea, name) => {
    expect(briefFromIdea(idea).name).toBe(name)
  })
})

describe('composeRunNeeds', () => {
  it('sends nothing when everything is left on Not sure', () => {
    expect(composeRunNeeds(emptyRunNeeds())).toBe('')
  })

  it('sends one line per answer', () => {
    expect(composeRunNeeds({ people: 'millions', speed: 'live', busy: '' })).toBe(
      'People using it: up to millions.\nSpeed: live, people see changes the moment they happen.',
    )
  })
})
