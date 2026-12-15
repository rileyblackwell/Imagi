import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import BaseFooter from '../BaseFooter.vue'

const stubs = {
  ImagiLogo: true,
  RouterLink: { props: ['to'], template: '<a :href="to"><slot /></a>' },
}

/**
 * The footer is a short colophon: wordmark and one line, three groups laid out
 * in rows, and a bottom line with the licence and the theme switch. It sits outside every
 * page's .spotlight root, so it carries its own.
 */
describe('BaseFooter', () => {
  const mountFooter = () => {
    setActivePinia(createPinia())
    return mount(BaseFooter, { global: { stubs } })
  }

  it('is its own Spotlight surface, in the Frame look', () => {
    const classes = mountFooter().find('footer').classes()
    expect(classes).toContain('spotlight')
    expect(classes).toContain('site-frame')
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

  it('lays each group out as one row rather than a tall column', () => {
    const w = mountFooter()
    w.findAll('nav ul').forEach((ul) => expect(ul.classes()).toContain('flex'))
    w.findAll('nav > div').forEach((g) => expect(g.classes()).toContain('flex'))
  })

  it('names the licence and offers the theme switch', () => {
    const w = mountFooter()
    expect(w.text()).toContain('MIT licensed')
    expect(w.findAll('[aria-label="Theme"] button').map((b) => b.text())).toEqual(['System', 'Light', 'Dark'])
  })
})
