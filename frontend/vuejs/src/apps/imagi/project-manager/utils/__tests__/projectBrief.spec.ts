import { describe, it, expect } from 'vitest'
import {
  briefFromIdea,
  composeDescription,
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

  it.each([
    ['', { name: '', idea: '', actions: '' }],
    [`  ${DOGS} `, { name: '', idea: DOGS, actions: '' }],
    // A short opener keeps the next sentence with it.
    ['Hi there. I want a shop for hot sauce. People pay by card.',
      { name: '', idea: 'Hi there. I want a shop for hot sauce.', actions: 'People pay by card.' }],
    // Abbreviations and decimals don't end a sentence.
    ['A shop for gear, e.g. shoes under $49.50 for runners',
      { name: '', idea: 'A shop for gear, e.g. shoes under $49.50 for runners', actions: '' }],
    [`${DOGS}\n- pick a time\n- pay a deposit`,
      { name: '', idea: DOGS, actions: '- pick a time\n- pay a deposit' }],
  ])('sorts %j into the steps', (idea, brief) => {
    expect(briefFromIdea(idea)).toEqual(brief)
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

describe('composeDescription', () => {
  it('opens on the idea and labels the rest, leaving out what was not answered', () => {
    expect(composeDescription({ idea: ' A bakery site. ', actions: '', records: '' })).toBe('A bakery site.')
    expect(composeDescription({ idea: 'A bakery site.', actions: 'Order bread', records: 'Loaves, orders' })).toBe(
      'A bakery site.\n\nWhat people can do:\nOrder bread\n\nWhat it keeps track of:\nLoaves, orders',
    )
  })
})
