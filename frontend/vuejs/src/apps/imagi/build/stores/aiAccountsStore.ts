/**
 * Which AI accounts the signed-in person has connected, for the workspace's
 * model menu. Read-only here: connecting and disconnecting happen on the
 * Connect your AI page.
 *
 * `connected` stays null until the server has said, and also when it can't
 * (no such endpoint yet, or a failed request). Null means "unknown", and the
 * menu then offers every model the server runs, so a missing answer never
 * leaves someone with an empty menu.
 *
 * While no account is connected the answer is null too: connecting isn't
 * switched on for everyone yet, and Imagi still runs every model itself, so
 * the menu keeps them all rather than leaving someone with nothing to pick.
 */
import { defineStore } from 'pinia'
import api from '@/shared/services/api'
import { toAccountId, type AIAccountId } from '../utils/aiAccounts'

/** Where the server lists the person's connected AI accounts. */
export const AI_ACCOUNTS_ENDPOINT = '/v1/auth/ai-accounts/'

interface AIAccountsState {
  connected: AIAccountId[] | null
  loaded: boolean
}

/** The ids of connected accounts in a server answer, which may be a list or
 *  `{ accounts: [...] }`, each entry naming its account by `provider`, `id`
 *  or `account`. An entry with a status counts only when connected. None
 *  connected reads as null (unknown), so every model stays on offer. */
export function parseConnectedAccounts(data: unknown): AIAccountId[] | null {
  const list = Array.isArray(data)
    ? data
    : data && typeof data === 'object' && Array.isArray((data as any).accounts)
      ? (data as any).accounts
      : null
  if (!list) return null
  const ids = new Set<AIAccountId>()
  for (const entry of list) {
    if (!entry || typeof entry !== 'object') continue
    const status = (entry as any).status
    if (typeof status === 'string' && status !== 'connected') continue
    if ((entry as any).connected === false) continue
    const id = toAccountId((entry as any).provider ?? (entry as any).account ?? (entry as any).id)
    if (id) ids.add(id)
  }
  return ids.size ? [...ids] : null
}

let inflight: Promise<void> | null = null

export const useAIAccountsStore = defineStore('aiAccounts', {
  state: (): AIAccountsState => ({ connected: null, loaded: false }),

  actions: {
    /** Ask the server once per page load; later calls reuse the answer unless
     *  `force` is set (after connecting an account, say). */
    async fetchConnected(force = false): Promise<void> {
      if (this.loaded && !force) return
      if (inflight) return inflight
      inflight = (async () => {
        try {
          const response = await api.get(AI_ACCOUNTS_ENDPOINT)
          this.connected = parseConnectedAccounts(response.data)
        } catch {
          // Not there yet, or it failed: unknown, never "none connected".
          this.connected = null
        } finally {
          this.loaded = true
          inflight = null
        }
      })()
      return inflight
    },
  },
})
