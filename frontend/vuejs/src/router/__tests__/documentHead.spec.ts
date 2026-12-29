import { describe, it, expect, beforeEach } from 'vitest'
import { applyRouteHead } from '../documentHead'

describe('applyRouteHead', () => {
  beforeEach(() => {
    document.head.innerHTML = `
      <title>Initial</title>
      <meta name="description" content="Initial description">
      <meta property="og:title" content="Initial">
      <meta property="og:description" content="Initial description">
      <meta name="twitter:title" content="Initial">
      <meta name="twitter:description" content="Initial description">
    `
  })

  it('sets the full brand title and description on the home route', () => {
    applyRouteHead(
      { title: 'Home', description: 'Home page summary.' },
      'home',
    )
    expect(document.title).toBe('Imagi — The Easiest Way to Build and Deploy Apps')
    expect(document.querySelector('meta[name="description"]')?.getAttribute('content')).toBe('Home page summary.')
    expect(document.querySelector('meta[property="og:title"]')?.getAttribute('content')).toBe(
      'Imagi — The Easiest Way to Build and Deploy Apps',
    )
    expect(document.querySelector('meta[name="twitter:description"]')?.getAttribute('content')).toBe(
      'Home page summary.',
    )
  })

  it('formats subpage titles with the — Imagi suffix and strips duplicate suffixes', () => {
    applyRouteHead({ title: 'About', description: 'About summary.' }, 'about')
    expect(document.title).toBe('About — Imagi')

    applyRouteHead({ title: 'Pricing - Imagi' }, 'Pricing')
    expect(document.title).toBe('Pricing — Imagi')
  })

  it('falls back to the default description when a route omits one', () => {
    applyRouteHead({ title: 'Documentation' }, 'docs')
    expect(document.title).toBe('Documentation — Imagi')
    expect(document.querySelector('meta[name="description"]')?.getAttribute('content')).toContain(
      'the easiest way to build and deploy apps',
    )
  })
})
