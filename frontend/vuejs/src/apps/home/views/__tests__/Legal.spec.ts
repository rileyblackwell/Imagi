import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import TermsOfService from '../TermsOfService.vue'
import PrivacyPolicy from '../PrivacyPolicy.vue'

const stubs = {
  DefaultLayout: { template: '<div class="layout"><slot /></div>' },
  ClosingSection: { props: ['title', 'secondaryButtonTo'], template: '<div class="closing-stub">{{ title }} {{ secondaryButtonTo }}</div>' }
}

describe.each([
  ['Terms of Service', TermsOfService, '/privacy'],
  ['Privacy Policy', PrivacyPolicy, '/terms']
])('%s (Frame)', (title, page, sibling) => {
  const wrapper = () => mount(page, { global: { stubs } })

  it('is a Frame page and follows the site theme', () => {
    const root = wrapper().element as HTMLElement
    expect(root.classList.contains('spotlight')).toBe(true)
    expect(root.classList.contains('frame-page')).toBe(true)
    expect(root.classList.contains('dark')).toBe(false)
  })

  it('opens with its title and the date it was last updated, with no marquee or light', () => {
    const w = wrapper()
    expect(w.find('.sl-opener h1').text()).toBe(title)
    expect(w.find('.legal-updated').text()).toMatch(/^Last updated: /)
    for (const gone of ['.sl-pill', '.sl-pip', '.sl-spot', '.sl-dots', '.editorial']) {
      expect(w.find(gone).exists()).toBe(false)
    }
  })

  it('keeps the legal text as numbered prose sections', () => {
    const w = wrapper()
    expect(w.findAll('.legal-prose h2').length).toBeGreaterThan(5)
    expect(w.find('.legal-prose .sec-num').text()).toBe('Section 01')
  })

  it('closes on the Spotlight prompt, linking to the other policy', () => {
    expect(wrapper().find('.closing-stub').text()).toBe(`Ready to start? ${sibling}`)
  })

  it('avoids nested <main> landmarks and links sections from an outside jump bar', () => {
    const w = wrapper()
    expect(w.find('main').exists()).toBe(false)
    const jumpNav = w.find('nav[aria-label="On this page"]')
    expect(jumpNav.exists()).toBe(true)
    expect(jumpNav.element.closest('.legal-prose')).toBeNull()
    expect(w.find('.legal-prose h2#section-01').exists()).toBe(true)
    expect(jumpNav.find('a[href="#section-01"]').exists()).toBe(true)
  })

  it('lists every section on this page, reading down two columns', () => {
    const w = wrapper()
    const items = w.findAll('.legal-toc__list > li')
    expect(items.length).toBe(w.findAll('.legal-prose h2').length)
    const rows = Math.ceil(items.length / 2)
    expect(w.find('.legal-toc__list').attributes('style')).toContain(`--legal-toc-rows: ${rows}`)
    expect(items[0].classes()).toContain('legal-toc__first')
    expect(items[rows].classes()).toContain('legal-toc__col-top')
    expect(items[0].find('a').text()).toMatch(/^01\s*\S/)
  })
})

describe('Legal text matches how Imagi works today', () => {
  const text = (page: unknown) => mount(page as never, { global: { stubs } }).find('.legal-prose').text()

  it('names the outside services that receive user data', () => {
    const privacy = text(PrivacyPolicy)
    for (const provider of ['Anthropic', 'OpenAI', 'Stripe', 'Railway']) {
      expect(privacy).toContain(provider)
    }
    expect(privacy).toContain('do not sell your personal information')
  })

  it('numbers every section, with no unnumbered tail', () => {
    for (const page of [PrivacyPolicy, TermsOfService]) {
      const eyebrows = mount(page, { global: { stubs } }).findAll('.legal-prose .sec-num').map(n => n.text())
      expect(eyebrows.every(e => /^Section \d\d$/.test(e))).toBe(true)
    }
  })

  it('does not promise publishing apps', () => {
    const terms = text(TermsOfService)
    expect(terms).toContain('Publishing your app to the internet from Imagi is not available yet')
  })
})
