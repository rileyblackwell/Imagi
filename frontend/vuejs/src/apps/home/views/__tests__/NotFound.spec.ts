import { describe, it, expect, beforeEach } from 'vitest'
import { mount, RouterLinkStub } from '@vue/test-utils'
import { setActivePinia, createPinia } from 'pinia'
import NotFound from '../NotFound.vue'
import router from '@/router'
import { useAuthStore } from '@/shared/stores/auth'

const mountPage = () =>
  mount(NotFound, {
    global: {
      stubs: {
        DefaultLayout: { template: '<div class="layout"><slot /></div>' },
        RouterLink: RouterLinkStub,
      },
    },
  })

describe('NotFound', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
  })

  it('says the page is not here, under the Spotlight opener', () => {
    const w = mountPage()
    expect(w.element.classList.contains('spotlight')).toBe(true)
    expect(w.find('.sl-opener h1').text()).toBe("This page isn't here")
    expect(w.find('.sl-eyebrow').text()).toBe('404')
  })

  it('sends a visitor home, with the docs as the quiet way on', () => {
    const links = mountPage().findAllComponents(RouterLinkStub)
    expect(links.map((l) => l.props('to'))).toEqual(['/', '/docs'])
    expect(links[0].text()).toContain('Go home')
  })

  it('sends a signed-in person to their projects', () => {
    const auth = useAuthStore()
    Object.defineProperty(auth, 'isAuthenticated', { get: () => true })
    const links = mountPage().findAllComponents(RouterLinkStub)
    expect(links[0].props('to')).toBe('/imagi/projects')
    expect(links[0].text()).toContain('Go to your projects')
  })

  it('is what the router shows for an address no route matches', () => {
    for (const path of ['/nope', '/docs/nope', '/some/where/else']) {
      expect(router.resolve(path).name).toBe('not-found')
    }
    expect(router.resolve('/payments/pricing').name).not.toBe('not-found')
    expect(router.resolve('/pricing').matched[0].redirect).toBe('/payments/pricing')
    expect(router.resolve('/docs/models').name).not.toBe('not-found')
  })
})
