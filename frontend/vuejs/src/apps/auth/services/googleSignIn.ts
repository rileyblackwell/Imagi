/**
 * Google sign-in calls. Kept apart from api.ts on purpose: api.ts is copied
 * file for file into the sign-in that every generated app ships with, and
 * generated apps don't offer Google sign-in.
 */
import api from '@/shared/services/api'
import { AuthAPI } from '@/apps/auth/services/api'
import type { AuthResponse } from '@/apps/auth/types/auth'

const API_PATH = '/v1/auth'

/** Which other ways to sign in the server offers (GET /sign-in-options/). */
export interface SignInOptions {
  google: { available: boolean }
}

export const GoogleSignInAPI = {
  async getSignInOptions(): Promise<SignInOptions> {
    const { data } = await api.get(`${API_PATH}/sign-in-options/`)
    return { google: { available: data?.google?.available === true } }
  },

  /**
   * Sign in (or create an account) with Google. Until the server is set up
   * for it this answers 503 with a plain `detail`, which the caller shows.
   * Once it works it returns the same `{ token, user }` as signing in.
   */
  async signIn(): Promise<{ data: AuthResponse }> {
    let csrfToken: string | null = null
    try {
      csrfToken = await AuthAPI.ensureCSRFToken()
    } catch {
      csrfToken = null
    }
    const response = await api.post(`${API_PATH}/google/`, {}, {
      headers: csrfToken && csrfToken !== 'bypass' ? { 'X-CSRFToken': csrfToken } : {},
      timeout: 15000
    })
    return {
      data: {
        token: response.data?.token || response.data?.key,
        user: response.data?.user || {}
      }
    }
  }
}
