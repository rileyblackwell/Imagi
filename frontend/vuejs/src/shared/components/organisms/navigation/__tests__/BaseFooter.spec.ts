import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import BaseFooter from '../BaseFooter.vue'

const stubs = {
  ImagiLogo: true,
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}

/**
 * The footer is short: the logo and three groups on top, and a bottom line with
 * what Imagi is, the licence and the theme switch. It sits outside every
 * page's .frame root, so it carries its own.
 */
describe('BaseFooter', () => {
  const mountFooter = () => {
    setActivePinia(createPinia())
    return mount(BaseFooter, { global: { stubs } })
  }

  it('is its own Frame surface', () => {
    const classes = mountFooter().find('footer').classes()
    expect(classes).toContain('frame')
  })

  it('labels its columns in sentence case, with no coral on hover', () => {
    const w = mountFooter()
    w.findAll('h2').forEach((h) => expect(h.classes()).not.toContain('uppercase'))
    expect(w.html()).not.toContain('coral')
  })

  it('groups its links under Product, Company and Legal', () => {
    const w = mountFooter()
    expect(w.findAll('h2').map((h) => h.text())).toEqual(['Product', 'Company', 'Legal'])
    const hrefs = w.findAll('nav a').map((a) => a.attributes('href'))
    expect(hrefs).toEqual(['/payments/pricing', '/docs', '/about', '/privacy', '/terms'])
    expect(w.text()).not.toContain('Projects')
    expect(w.text()).not.toContain('GitHub')
  })

  it('shows the nav bar logo, and group names in ink with links in grey', () => {
    const w = mountFooter()
    expect(w.find('imagi-logo-stub').exists()).toBe(true)
    w.findAll('h2').forEach((h) => expect(h.classes()).toContain('text-sl-text'))
    w.findAll('nav a').forEach((a) => expect(a.classes()).toContain('text-sl-muted'))
  })

  it('puts the line about Imagi, the copyright and the theme switch on the bottom line', () => {
    const w = mountFooter()
    const bar = w.find('.border-t-sl-line.py-4')
    expect(bar.text()).toContain('Imagi is the easiest way to build and deploy apps.')
    expect(bar.text()).toContain('MIT licensed')
    expect(bar.find('[aria-label="Theme"]').exists()).toBe(true)
  })

  it('keeps the theme switch last on the copyright line, at the right edge', () => {
    const toggle = mountFooter().find('[aria-label="Theme"]')
    const line = toggle.element.parentElement!
    expect(line.textContent).toContain('©')
    expect(line.lastElementChild).toBe(toggle.element)
    expect(line.classList.contains('justify-between')).toBe(true)
    expect(line.classList.contains('flex-wrap')).toBe(false)
  })

  it('names the licence and offers the theme switch', () => {
    const w = mountFooter()
    expect(w.text()).toContain('MIT licensed')
    expect(w.findAll('[aria-label="Theme"] button').map((b) => b.text())).toEqual(['System', 'Light', 'Dark'])
  })
})
