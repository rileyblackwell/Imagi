import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises, RouterLinkStub } from '@vue/test-utils'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))

const auth = vi.hoisted(() => ({ isAuthenticated: true, user: { id: 5, username: 'ada' } }))
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => auth }))

const SettingsAPI = vi.hoisted(() => ({
  listAiAccounts: vi.fn(),
  connectAiAccount: vi.fn(),
  disconnectAiAccount: vi.fn(),
}))
vi.mock('@/apps/settings/services/api', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/apps/settings/services/api')>()
  return { ...real, SettingsAPI }
})

import AiSetup from '../AiSetup.vue'

const ACCOUNTS = [
  { provider: 'openai', name: 'ChatGPT', connected: false, available: false, note: 'Uses your ChatGPT Plus or Pro plan.', account_email: null },
  { provider: 'gemini', name: 'Gemini', connected: true, available: true, note: 'Uses your Google AI Ultra plan.', account_email: 'ada@example.com' },
]

const mountPage = () =>
  mount(AiSetup, {
    global: {
      stubs: {
        DefaultLayout: { template: '<div class="layout"><slot /></div>' },
        RouterLink: RouterLinkStub,
      },
    },
  })

describe('AiSetup (connect your AI accounts)', () => {
  beforeEach(() => {
    localStorage.clear()
    push.mockReset()
    SettingsAPI.listAiAccounts.mockReset().mockResolvedValue(ACCOUNTS.map((a) => ({ ...a })))
    SettingsAPI.connectAiAccount.mockReset()
    SettingsAPI.disconnectAiAccount.mockReset().mockResolvedValue(undefined)
  })

  it('opens on the Spotlight stage with plain words and one lit button', async () => {
    const w = mountPage()
    await flushPromises()
    expect(w.find('.sl-eyebrow').text()).toBe('Before you build')
    expect(w.find('h1').text()).toBe('Connect your AI accounts')
    expect(w.find('h1 .sl-run').exists()).toBe(true)
    expect(w.find('.sl-lede').text()).toContain("so you don't pay twice")
    expect(w.findAll('.sl-btn-lit')).toHaveLength(1)
    expect(w.find('#ai-setup-continue').text()).toBe('Continue to Imagi')
    expect(w.find('#ai-setup-skip').text()).toBe('Skip for now')
    expect(w.text()).toContain('Settings')
    for (const word of ['MCP', 'OAuth', 'API', 'token', 'SSO']) expect(w.text()).not.toContain(word)
  })

  it('shows a card per account with its note and status', async () => {
    const w = mountPage()
    expect(w.find('[role="status"]').text()).toContain('Loading')
    await flushPromises()
    const cards = w.findAll('.ai-account')
    expect(cards).toHaveLength(2)
    expect(cards[0].text()).toContain('ChatGPT')
    expect(cards[0].text()).toContain('Uses your ChatGPT Plus or Pro plan.')
    expect(cards[0].find('.ai-account__status').text()).toBe('Not connected')
    expect(cards[0].find('button').text()).toBe('Connect ChatGPT')
    expect(cards[1].find('.ai-account__status').text()).toBe('Connected')
    expect(cards[1].text()).toContain('ada@example.com')
    expect(cards[1].find('button').text()).toBe('Disconnect')
    expect(w.text()).toContain("Claude isn't available yet. Anthropic doesn't let other apps use Claude subscriptions.")
  })

  it("shows the server's sentence on the card when connecting isn't set up", async () => {
    SettingsAPI.connectAiAccount.mockRejectedValue({
      response: { status: 503, data: { detail: "Connecting ChatGPT isn't set up yet." } },
    })
    const w = mountPage()
    await flushPromises()
    await w.findAll('.ai-account')[0].find('button').trigger('click')
    await flushPromises()
    expect(SettingsAPI.connectAiAccount).toHaveBeenCalledWith('openai')
    const card = w.findAll('.ai-account')[0]
    expect(card.find('.ai-account__message').text()).toBe("Connecting ChatGPT isn't set up yet.")
    expect(w.findAll('.ai-account')[1].find('.ai-account__message').exists()).toBe(false)
  })

  it('disconnects a connected account', async () => {
    const w = mountPage()
    await flushPromises()
    await w.findAll('.ai-account')[1].find('button').trigger('click')
    await flushPromises()
    expect(SettingsAPI.disconnectAiAccount).toHaveBeenCalledWith('gemini')
    expect(w.findAll('.ai-account')[1].find('.ai-account__status').text()).toBe('Not connected')
  })

  it('says so when the accounts cannot be loaded, and can try again', async () => {
    SettingsAPI.listAiAccounts.mockRejectedValueOnce(new Error('Network Error'))
    const w = mountPage()
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain("couldn't load your AI accounts")
    await w.findAll('button').find((b) => b.text() === 'Try again')!.trigger('click')
    await flushPromises()
    expect(w.findAll('.ai-account')).toHaveLength(2)
  })

  it.each([['#ai-setup-continue'], ['#ai-setup-skip']])('%s remembers the choice and goes to projects', async (sel) => {
    const w = mountPage()
    await flushPromises()
    await w.find(sel).trigger('click')
    expect(localStorage.getItem('imagi:ai-setup-done:5')).toBe('true')
    expect(push).toHaveBeenCalledWith({ name: 'projects' })
  })
})
