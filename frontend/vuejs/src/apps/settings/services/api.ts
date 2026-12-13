/**
 * Settings API: the signed-in person's AI accounts. Everything goes through
 * the shared `api` client under the same
 * base path as AuthAPI (`/v1/auth`), so the token and CSRF headers come from
 * its interceptors.
 *
 * Errors are left as axios errors; `errorMessage` and `fieldErrors` below turn
 * them into words the page can show.
 */
import api from '@/shared/services/api'

const API_PATH = '/v1/auth'

export type AiProvider = 'openai' | 'gemini'

export interface AiAccount {
  provider: AiProvider
  name: string
  connected: boolean
  available: boolean
  note: string
  account_email: string | null
}

export const SettingsAPI = {
  async listAiAccounts(): Promise<AiAccount[]> {
    const { data } = await api.get(`${API_PATH}/ai-accounts/`)
    return Array.isArray(data?.accounts) ? data.accounts : []
  },

  /** Today the server answers 503 with a plain `detail`. */
  async connectAiAccount(provider: AiProvider): Promise<unknown> {
    const { data } = await api.post(`${API_PATH}/ai-accounts/${provider}/connect/`, {})
    return data
  },

  async disconnectAiAccount(provider: AiProvider): Promise<void> {
    await api.delete(`${API_PATH}/ai-accounts/${provider}/`)
  },
}

function firstMessage(value: unknown): string | null {
  if (Array.isArray(value)) return value.length ? String(value[0]) : null
  if (typeof value === 'string' && value.trim()) return value
  return null
}

/**
 * The server's own words for a failed request (`detail`, or the first field
 * message), else the fallback. Network failures get the fallback too: the
 * raw axios message is not written for people.
 */
export function errorMessage(error: unknown, fallback: string): string {
  const data = (error as { response?: { data?: unknown } })?.response?.data
  if (data && typeof data === 'object') {
    const record = data as Record<string, unknown>
    const detail = firstMessage(record.detail)
    if (detail) return detail
    const nonField = firstMessage(record.non_field_errors)
    if (nonField) return nonField
    for (const value of Object.values(record)) {
      const message = firstMessage(value)
      if (message) return message
    }
  }
  return fallback
}

/** Per-field messages from a 400 (`{"email": ["…"]}` → `{ email: "…" }`). */
export function fieldErrors(error: unknown): Record<string, string> {
  const data = (error as { response?: { data?: unknown } })?.response?.data
  const out: Record<string, string> = {}
  if (!data || typeof data !== 'object') return out
  for (const [key, value] of Object.entries(data as Record<string, unknown>)) {
    if (key === 'detail' || key === 'non_field_errors') continue
    const message = firstMessage(value)
    if (message) out[key] = message
  }
  return out
}
