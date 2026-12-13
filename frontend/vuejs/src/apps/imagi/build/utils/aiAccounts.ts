/**
 * The AI accounts a person can build with, and which models belong to each.
 *
 * People connect their own AI subscriptions (ChatGPT, Gemini, ...) instead of
 * paying Imagi per token, so the workspace's model menu is grouped by account
 * rather than by model maker: someone with only ChatGPT connected sees only
 * ChatGPT's models, and someone with ChatGPT and Gemini sees both, side by
 * side. The names here are the ones people know the accounts by.
 */
import type { AIModel } from '../types/services'

export type AIAccountId = 'chatgpt' | 'claude' | 'gemini'

export interface AIAccount {
  id: AIAccountId
  /** The name people know the account by. */
  name: string
  /** Which model provider serves the account's models. */
  provider: AIModel['provider']
}

/** In the order the menu lists them. */
export const AI_ACCOUNTS: readonly AIAccount[] = [
  { id: 'chatgpt', name: 'ChatGPT', provider: 'openai' },
  { id: 'claude', name: 'Claude', provider: 'anthropic' },
  { id: 'gemini', name: 'Gemini', provider: 'google' },
]

// Every spelling a server or an older client might use for an account.
const ACCOUNT_ALIASES: Record<string, AIAccountId> = {
  chatgpt: 'chatgpt',
  openai: 'chatgpt',
  claude: 'claude',
  anthropic: 'claude',
  gemini: 'gemini',
  google: 'gemini',
}

/** The account id for a provider or account name, or null if unknown. */
export function toAccountId(value: unknown): AIAccountId | null {
  if (typeof value !== 'string') return null
  return ACCOUNT_ALIASES[value.trim().toLowerCase()] ?? null
}

export function accountById(id: AIAccountId): AIAccount {
  return AI_ACCOUNTS.find(a => a.id === id)!
}

/** The account a model belongs to, from its provider. Unknown providers
 *  (a local model, say) belong to none. */
export function accountForModel(model: Pick<AIModel, 'provider'> | null | undefined): AIAccountId | null {
  return model ? toAccountId(model.provider) : null
}

/**
 * The accounts the model menu offers: those with at least one model on offer
 * and, when we know which accounts the person has connected, only those.
 * `connected` is null while that is unknown (or the server can't say yet),
 * and then every account with models is offered, as before accounts existed.
 */
export function offeredAccounts(
  models: readonly Pick<AIModel, 'provider'>[],
  connected: readonly AIAccountId[] | null
): AIAccount[] {
  const withModels = new Set(models.map(m => accountForModel(m)).filter(Boolean))
  return AI_ACCOUNTS.filter(
    a => withModels.has(a.id) && (connected === null || connected.includes(a.id))
  )
}
