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
const aiAccounts = vi.hoisted(() => ({ fetchConnected: vi.fn().mockResolvedValue(undefined) }))
vi.mock('@/apps/imagi/build/stores/aiAccountsStore', () => ({ useAIAccountsStore: () => aiAccounts }))

vi.mock('@/apps/settings/services/api', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/apps/settings/services/api')>()
  return { ...real, SettingsAPI }
})

import AiSetup from '../AiSetup.vue'
import { peekPendingIdea, savePendingIdea } from '@/apps/home/utils/pendingIdea'

const CHATGPT = { provider: 'openai', name: 'ChatGPT', note: 'Uses your ChatGPT Plus or Pro plan.' }
const ACCOUNTS = [{ ...CHATGPT, connected: false, available: true, plan_enabled: false, account_email: null }]
const CONNECTED = [{ ...CHATGPT, connected: true, available: true, plan_enabled: true, account_email: 'ada@example.com' }]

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
    sessionStorage.clear()
    window.history.replaceState(null, '', '/imagi/connect')
    push.mockReset()
    aiAccounts.fetchConnected.mockClear()
    SettingsAPI.listAiAccounts.mockReset().mockResolvedValue(ACCOUNTS.map((a) => ({ ...a })))
    SettingsAPI.connectAiAccount.mockReset()
    SettingsAPI.disconnectAiAccount.mockReset().mockResolvedValue(undefined)
  })

  it('opens in the Frame look with plain words and one ink button', async () => {
    const w = mountPage()
    await flushPromises()
    expect(w.classes()).toEqual(expect.arrayContaining(['frame']))
    expect(w.find('.sl-eyebrow').text()).toBe('Before you build')
    expect(w.find('h1').text()).toBe('Connect your AI accounts')
    expect(w.find('h1 .sl-run').exists()).toBe(false)
    expect(w.find('.sl-lede').text()).toContain("so you don't pay twice")
    expect(w.findAll('.sl-btn-lit')).toHaveLength(0)
    expect(w.findAll('.ai-setup__next .btn:not(.btn--second)')).toHaveLength(1)
    expect(w.find('.ai-setup__next .btn:not(.btn--second)').attributes('id')).toBe('ai-setup-continue')
    expect(w.find('#ai-setup-continue').text()).toBe('Continue to Imagi')
    expect(w.find('#ai-setup-skip').text()).toBe('Skip for now')
    expect(w.text()).toContain('Settings')
    for (const word of ['MCP', 'OAuth', 'API', 'token', 'SSO']) expect(w.text()).not.toContain(word)
  })

  it('shows the ChatGPT card with its note and status, and Claude underneath', async () => {
    const w = mountPage()
    expect(w.find('[role="status"]').text()).toContain('Loading')
    await flushPromises()
    // One panel, titled Your AI accounts, with a row per account
    expect(w.find('.ai-accounts__panel h2').text()).toBe('Your AI accounts')
    const cards = w.findAll('.ai-accounts__panel .ai-account')
    expect(cards).toHaveLength(1)
    expect(cards[0].text()).toContain('ChatGPT')
    expect(cards[0].text()).toContain('Uses your ChatGPT Plus or Pro plan.')
    expect(cards[0].find('.ai-account__status').text()).toBe('Not connected')
    expect(cards[0].find('.ai-account__status').classes()).not.toContain('is-ok')
    expect(cards[0].find('button').text()).toBe('Connect ChatGPT')
    expect(cards[0].find('button').classes()).not.toContain('btn--second')
    expect(w.text()).not.toContain('Gemini')
    expect(w.text()).toContain("Claude isn't available yet. Anthropic doesn't let other apps use Claude subscriptions.")
  })

  it('opens ChatGPT\'s sign-in page, coming back to this screen', async () => {
    const assign = vi.fn()
    const original = window.location
    Object.defineProperty(window, 'location', { configurable: true, value: { ...original, href: original.href, assign } })
    SettingsAPI.connectAiAccount.mockResolvedValue({ authorize_url: 'https://auth.openai.com/api/accounts/authorize?client_id=x' })
    try {
      const w = mountPage()
      await flushPromises()
      await w.find('.ai-account button').trigger('click')
      await flushPromises()
      expect(SettingsAPI.connectAiAccount).toHaveBeenCalledWith('openai', '/imagi/connect')
      expect(assign).toHaveBeenCalledWith('https://auth.openai.com/api/accounts/authorize?client_id=x')
    } finally {
      Object.defineProperty(window, 'location', { configurable: true, value: original })
    }
  })

  it('says Coming soon, with no button, while connecting is not open', async () => {
    SettingsAPI.listAiAccounts.mockResolvedValue([{ ...ACCOUNTS[0], available: false }])
    const w = mountPage()
    await flushPromises()
    const card = w.find('.ai-account')
    expect(card.find('.ai-account__status').text()).toBe('Coming soon')
    expect(card.find('.ai-account__soon').text()).toContain("isn't open yet")
    expect(card.find('button').exists()).toBe(false)
  })

  it("shows the server's sentence on the card when connecting fails to start", async () => {
    SettingsAPI.connectAiAccount.mockRejectedValue({
      response: { status: 503, data: { detail: "Connecting ChatGPT isn't set up yet." } },
    })
    const w = mountPage()
    await flushPromises()
    await w.find('.ai-account button').trigger('click')
    await flushPromises()
    expect(w.find('.ai-account__message').text()).toBe("Connecting ChatGPT isn't set up yet.")
  })

  it.each([
    ['?chatgpt=error&reason=declined', "sign-in was cancelled"],
    ['?chatgpt=error&reason=other_browser', 'same browser'],
    ['?chatgpt=error&reason=weird', "couldn't connect ChatGPT"],
  ])('turns the result in the address (%s) into a plain sentence, then clears it', async (query, words) => {
    window.history.replaceState(null, '', `/imagi/connect${query}`)
    const w = mountPage()
    await flushPromises()
    expect(w.find('.ai-account__message').text()).toContain(words)
    expect(window.location.search).toBe('')
  })

  it('disconnects a connected account and tells the rest of the app', async () => {
    SettingsAPI.listAiAccounts.mockResolvedValue(CONNECTED.map((a) => ({ ...a })))
    const w = mountPage()
    await flushPromises()
    expect(w.find('.ai-account__status').text()).toBe('Connected')
    expect(w.find('.ai-account__status').classes()).toContain('is-ok')
    expect(w.text()).toContain('ada@example.com')
    await w.find('.ai-account button').trigger('click')
    await flushPromises()
    expect(SettingsAPI.disconnectAiAccount).toHaveBeenCalledWith('openai')
    expect(w.find('.ai-account__status').text()).toBe('Not connected')
    expect(aiAccounts.fetchConnected).toHaveBeenCalledWith(true)
  })

  it('offers Connect again when plan use was not allowed', async () => {
    SettingsAPI.listAiAccounts.mockResolvedValue([{ ...CONNECTED[0], plan_enabled: false }])
    const w = mountPage()
    await flushPromises()
    expect(w.find('.ai-account__plan-off').text()).toContain("can't use your plan yet")
    expect(w.findAll('.ai-account button').map((b) => b.text())).toEqual(['Connect again', 'Disconnect'])
  })

  it('says so when the accounts cannot be loaded, and can try again', async () => {
    SettingsAPI.listAiAccounts.mockRejectedValueOnce(new Error('Network Error'))
    const w = mountPage()
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain("couldn't load your AI accounts")
    await w.findAll('button').find((b) => b.text() === 'Try again')!.trigger('click')
    await flushPromises()
    expect(w.findAll('.ai-account')).toHaveLength(1)
  })

  it.each([['#ai-setup-continue'], ['#ai-setup-skip']])('%s lets them into their projects for this visit', async (sel) => {
    const w = mountPage()
    await flushPromises()
    await w.find(sel).trigger('click')
    expect(sessionStorage.getItem('imagi:ai-setup-skipped:5')).toBe('true')
    expect(localStorage.getItem('imagi:ai-setup-skipped:5')).toBeNull()
    expect(push).toHaveBeenCalledWith({ name: 'projects' })
  })

  it('carries on to the create page when an idea from the home page is waiting', async () => {
    savePendingIdea('A booking site for my barbershop')
    const w = mountPage()
    await flushPromises()
    await w.find('#ai-setup-skip').trigger('click')
    expect(push).toHaveBeenCalledWith({ name: 'project-create' })
    expect(peekPendingIdea()).toBe('A booking site for my barbershop')
  })
})
