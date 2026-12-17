import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, RouterLinkStub } from '@vue/test-utils'
import { reactive, nextTick } from 'vue'

const route = reactive({ params: {} as Record<string, string> })
const replace = vi.fn()
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace }) }))

import Settings from '../Settings.vue'

const stubs = {
  DefaultLayout: { template: '<div class="layout"><slot /></div>' },
  RouterLink: RouterLinkStub,
  ProfileSection: { template: '<div class="stub-profile" />' },
  AppearanceSection: { template: '<div class="stub-appearance" />' },
  AiAccountList: { template: '<div class="stub-ai-accounts" />' },
  ConnectorsSection: { template: '<div class="stub-connectors" />' },
  PlanSection: { template: '<div class="stub-plan" />' },
  SecuritySection: { template: '<div class="stub-security" />' },
  DefaultModelsForm: { template: '<div class="stub-models" />' },
}

const mountPage = () => mount(Settings, { global: { stubs } })

describe('Settings', () => {
  beforeEach(() => {
    route.params = {}
    replace.mockReset()
  })

  it('lists every section, in plain words, with Profile first', () => {
    const w = mountPage()
    expect(w.find('h1').text()).toBe('Settings')
    const links = w.find('nav[aria-label="Settings"]').findAllComponents(RouterLinkStub)
    expect(links.map((l) => l.text())).toEqual([
      'Profile', 'Appearance', 'AI accounts', 'Models', 'Connectors', 'Plan and usage', 'Account and security',
    ])
    expect(links[4].props('to')).toEqual({ name: 'settings', params: { section: 'connectors' } })
    for (const word of ['MCP', 'OAuth', 'API', 'SSO']) expect(w.text()).not.toContain(word)
  })

  it('shows Profile by default and marks it as the current section', () => {
    const w = mountPage()
    expect(w.find('.stub-profile').exists()).toBe(true)
    const active = w.find('.settings-nav__link.is-active')
    expect(active.text()).toBe('Profile')
    expect(active.attributes('aria-current')).toBe('page')
  })

  it('shows the section named in the address', async () => {
    route.params = { section: 'ai-accounts' }
    const w = mountPage()
    expect(w.find('#settings-ai-accounts-title').text()).toBe('AI accounts')
    expect(w.find('.stub-ai-accounts').exists()).toBe(true)

    route.params = { section: 'connectors' }
    await nextTick()
    expect(w.find('.stub-connectors').exists()).toBe(true)
    expect(w.find('.settings-nav__link.is-active').text()).toBe('Connectors')
  })

  it('shows the default models under Models', () => {
    route.params = { section: 'models' }
    const w = mountPage()
    expect(w.find('#settings-models-title').text()).toBe('Models')
    expect(w.find('.stub-models').exists()).toBe(true)
  })

  it('sends an unknown section back to Profile', () => {
    route.params = { section: 'nope' }
    const w = mountPage()
    expect(w.find('.stub-profile').exists()).toBe(true)
    expect(replace).toHaveBeenCalledWith({ name: 'settings', params: { section: 'profile' } })
  })
})
