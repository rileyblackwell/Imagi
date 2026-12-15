import { describe, it, expect } from 'vitest'
import { mount, RouterLinkStub } from '@vue/test-utils'
import ImagiLogo from '../ImagiLogo.vue'

const mountLogo = (props: object = {}) =>
  mount(ImagiLogo, { props, global: { stubs: { RouterLink: RouterLinkStub } } })

describe('ImagiLogo', () => {
  it('names the brand for assistive tech, since the last visible i is a dotless glyph', () => {
    const wrapper = mountLogo()
    expect(wrapper.attributes('aria-label')).toBe('Imagi')
    expect(wrapper.find('.wordmark').attributes('aria-hidden')).toBe('true')
  })

  it('spells imagi with only the last i dotless, carrying the painted dot', () => {
    const wrapper = mountLogo()
    expect(wrapper.find('.wordmark').text()).toBe('imagı')
    const lit = wrapper.findAll('.wordmark__i')
    expect(lit).toHaveLength(1)
    expect(lit[0].classes()).toContain('wordmark__i--lit')
    expect(lit[0].find('.wordmark__dot').exists()).toBe(true)
  })

  it('sets the word in the Frame face, Instrument Sans', () => {
    expect(mountLogo().find('.wordmark').classes().join(' ')).toContain("Instrument_Sans")
  })

  it('links home by default and to the given destination otherwise', () => {
    expect(mountLogo().findComponent(RouterLinkStub).props('to')).toBe('/')
    expect(mountLogo({ to: '/projects' }).findComponent(RouterLinkStub).props('to')).toBe('/projects')
  })

  it('maps the size variants onto text sizes', () => {
    expect(mountLogo({ size: 'sm' }).find('.wordmark').classes()).toContain('text-lg')
    expect(mountLogo({ size: 'xl' }).find('.wordmark').classes()).toContain('text-4xl')
  })
})

describe('ImagiWordmark', () => {
  it('renders the bare wordmark with no link, and can take the size of the text around it', async () => {
    const { default: ImagiWordmark } = await import('../ImagiWordmark.vue')
    const w = mount(ImagiWordmark, { props: { size: 'inherit' } })
    expect(w.element.tagName).toBe('SPAN')
    expect(w.find('a').exists()).toBe(false)
    expect(w.text()).toBe('imagı')
    expect(w.classes()).toContain('text-[1em]')
    expect(w.attributes('aria-hidden')).toBe('true')
  })
})
