import { describe, it, expect, beforeEach, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import api from '@/shared/services/api'
import {
  useAIAccountsStore,
  parseConnectedAccounts,
  AI_ACCOUNTS_ENDPOINT,
} from '@/apps/imagi/build/stores/aiAccountsStore'
import { offeredAccounts, toAccountId } from '@/apps/imagi/build/utils/aiAccounts'
import { AI_MODELS } from '@/apps/imagi/build/types/services'

vi.mock('@/shared/services/api', () => ({ default: { get: vi.fn() } }))

describe('AI accounts', () => {
  it('knows each account by the names servers use for it', () => {
    expect(toAccountId('openai')).toBe('chatgpt')
    expect(toAccountId('ChatGPT')).toBe('chatgpt')
    expect(toAccountId('google')).toBe('gemini')
    expect(toAccountId('anthropic')).toBe('claude')
    expect(toAccountId('mistral')).toBeNull()
    expect(toAccountId(undefined)).toBeNull()
  })

  it('offers every account with models while connections are unknown', () => {
    expect(offeredAccounts(AI_MODELS, null).map(a => a.name)).toEqual(['ChatGPT', 'Claude'])
  })

  it('offers only connected accounts that have models', () => {
    expect(offeredAccounts(AI_MODELS, ['chatgpt']).map(a => a.id)).toEqual(['chatgpt'])
    // Gemini is connected but no Gemini model is on offer yet.
    expect(offeredAccounts(AI_MODELS, ['chatgpt', 'gemini']).map(a => a.id)).toEqual(['chatgpt'])
    expect(offeredAccounts(
      [...AI_MODELS, { provider: 'google' as const }],
      ['chatgpt', 'gemini'],
    ).map(a => a.id)).toEqual(['chatgpt', 'gemini'])
    expect(offeredAccounts(AI_MODELS, [])).toEqual([])
  })
})

describe('parseConnectedAccounts', () => {
  it('reads a list or { accounts }, by provider, account or id', () => {
    expect(parseConnectedAccounts([{ provider: 'chatgpt' }, { id: 'gemini' }])).toEqual(['chatgpt', 'gemini'])
    expect(parseConnectedAccounts({ accounts: [{ account: 'openai' }] })).toEqual(['chatgpt'])
  })

  it('leaves out accounts that are not connected', () => {
    expect(parseConnectedAccounts([
      { provider: 'chatgpt', status: 'connected' },
      { provider: 'gemini', status: 'expired' },
      { provider: 'claude', connected: false },
    ])).toEqual(['chatgpt'])
  })

  it("reads the Connect your AI page's answer", () => {
    expect(parseConnectedAccounts({ accounts: [
      { provider: 'openai', name: 'ChatGPT', connected: true, available: true },
      { provider: 'gemini', name: 'Gemini', connected: false, available: false },
    ] })).toEqual(['chatgpt'])
  })

  it('keeps every model on offer while no account is connected', () => {
    expect(parseConnectedAccounts({ accounts: [
      { provider: 'openai', connected: false },
      { provider: 'gemini', connected: false },
    ] })).toBeNull()
    expect(parseConnectedAccounts([])).toBeNull()
  })

  it('treats an answer it cannot read as unknown', () => {
    expect(parseConnectedAccounts({ detail: 'nope' })).toBeNull()
    expect(parseConnectedAccounts(null)).toBeNull()
  })
})

describe('useAIAccountsStore', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.mocked(api.get).mockReset()
  })

  it('loads the connected accounts once', async () => {
    vi.mocked(api.get).mockResolvedValue({ data: [{ provider: 'chatgpt' }] } as any)
    const store = useAIAccountsStore()
    await store.fetchConnected()
    await store.fetchConnected()
    expect(api.get).toHaveBeenCalledTimes(1)
    expect(api.get).toHaveBeenCalledWith(AI_ACCOUNTS_ENDPOINT)
    expect(store.connected).toEqual(['chatgpt'])
  })

  it('stays unknown, never empty, when the server cannot say', async () => {
    vi.mocked(api.get).mockRejectedValue({ response: { status: 404 } })
    const store = useAIAccountsStore()
    await store.fetchConnected()
    expect(store.loaded).toBe(true)
    expect(store.connected).toBeNull()
  })
})
