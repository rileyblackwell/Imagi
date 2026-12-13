/**
 * Settings API: the signed-in person's AI accounts, connectors, password and
 * profile. Everything goes through the shared `api` client under the same
 * base path as AuthAPI (`/v1/auth`), so the token and CSRF headers come from
 * its interceptors.
 *
 * Errors are left as axios errors; `errorMessage` and `fieldErrors` below turn
 * them into words the page can show.
 */
import api from '@/shared/services/api'
import type { User } from '@/apps/auth/types/auth'

const API_PATH = '/v1/auth'

export type AiProvider = 'openai' | 'gemini'

export interface AiAccount {
  provider: AiProvider
  name: string
  connected: boolean
  available: boolean
  note: string
  /** Signed in and allowed Imagi to use their plan (they can decline that). */
  plan_enabled?: boolean
  account_email: string | null
}

/** Where a sign-in started, so the server sends people back to the same page. */
export type AiConnectReturn = '/imagi/connect' | '/settings/ai-accounts'

export interface Connector {
  id: number
  name: string
  url: string
  created_at: string
}

export interface PasswordChange {
  current_password: string
  new_password: string
}

export interface ProfileChange {
  username?: string
  email?: string
}

export const SettingsAPI = {
  async listAiAccounts(): Promise<AiAccount[]> {
    const { data } = await api.get(`${API_PATH}/ai-accounts/`)
    return Array.isArray(data?.accounts) ? data.accounts : []
  },

  /** Starts a sign-in: the server answers with the provider's sign-in
   *  address (`authorize_url`) for the browser to open, or 503 with a plain
   *  `detail` while connecting isn't switched on. */
  async connectAiAccount(provider: AiProvider, next?: AiConnectReturn): Promise<{ authorize_url?: string }> {
    const { data } = await api.post(`${API_PATH}/ai-accounts/${provider}/connect/`, next ? { next } : {})
    return data ?? {}
  },

  async disconnectAiAccount(provider: AiProvider): Promise<void> {
    await api.delete(`${API_PATH}/ai-accounts/${provider}/`)
  },

  async listConnectors(): Promise<Connector[]> {
    const { data } = await api.get(`${API_PATH}/connectors/`)
    return Array.isArray(data?.connectors) ? data.connectors : []
  },

  async addConnector(payload: { name: string; url: string }): Promise<Connector> {
    const { data } = await api.post(`${API_PATH}/connectors/`, payload)
    return data
  },

  async removeConnector(id: number): Promise<void> {
    await api.delete(`${API_PATH}/connectors/${id}/`)
  },

  async changePassword(payload: PasswordChange): Promise<string> {
    const { data } = await api.post(`${API_PATH}/password/`, payload)
    return typeof data?.detail === 'string' ? data.detail : 'Your password was changed.'
  },

  async updateProfile(payload: ProfileChange): Promise<User> {
    const { data } = await api.patch(`${API_PATH}/user/`, payload)
    return data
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
