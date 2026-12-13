import { create } from 'zustand'
import { AuthAPI } from '../services/api'
import { useAuthStore as useGlobalAuthStore } from '@/shared/stores/auth'
import type { LoginCredentials, AuthResponse, UserRegistrationData, User } from '../types/auth'

/**
 * Auth module store for handling authentication-specific processes.
 *
 * This store manages local state for sign-in, sign-out and registration
 * (loading, errors) while delegating who-is-signed-in to the global auth
 * store in @/shared/stores/auth, which the rest of the app reads.
 *
 * Read it like any Zustand store:
 *
 *   const user = useAuthStore((s) => s.user)
 *   const logout = useAuthStore((s) => s.logout)
 */
interface AuthModuleState {
  loading: boolean
  error: string | null
  isLoggingOut: boolean
  lastAuthAction: string | null
  // Mirrored from the global auth store, so components can read them here.
  user: User | null
  isAuthenticated: boolean
  initialized: boolean
  login: (credentials: LoginCredentials) => Promise<AuthResponse>
  register: (userData: UserRegistrationData) => Promise<AuthResponse>
  /** Sign out. Pass React Router's navigate to go home afterwards. */
  logout: (navigate?: (to: string) => void | Promise<void>) => Promise<void>
  initAuth: () => Promise<void | boolean>
  clearError: () => void
}

const global = () => useGlobalAuthStore.getState()

export const useAuthStore = create<AuthModuleState>((set, get) => ({
  loading: false,
  error: null,
  isLoggingOut: false,
  lastAuthAction: null,
  user: global().user as User | null,
  isAuthenticated: global().isAuthenticated,
  initialized: global().initialized,

  login: async (credentials) => {
    try {
      set({ loading: true, error: null, lastAuthAction: 'login' })

      const response = await AuthAPI.login(credentials)

      // Handle successful login using global auth store
      if (response?.data?.token) {
        global().setAuthState(response.data.user, response.data.token)
        return response.data
      }

      throw new Error('Invalid response from server')
    } catch (err: any) {
      set({ error: err?.message || 'Login failed' })
      throw err
    } finally {
      set({ loading: false })
    }
  },

  register: async (userData) => {
    try {
      set({ loading: true, error: null, lastAuthAction: 'register' })

      const response = await AuthAPI.register(userData)

      // Handle successful registration using global auth store
      if (response?.data?.token) {
        global().setAuthState(response.data.user, response.data.token)
        return response.data
      }

      throw new Error('Invalid response from server')
    } catch (err: any) {
      set({ error: err?.message || 'Registration failed' })
      throw err
    } finally {
      set({ loading: false })
    }
  },

  logout: async (navigate) => {
    if (get().isLoggingOut) return

    let serverLogoutFailed = false

    try {
      set({ isLoggingOut: true, lastAuthAction: 'logout' })

      if (global().isAuthenticated) {
        await AuthAPI.logout()
      }
    } catch (err) {
      // The server-side token deletion did not happen, so the token may still
      // be valid. Recorded rather than swallowed: the local teardown below
      // runs either way, but the user needs to know the session may live on.
      serverLogoutFailed = true
      console.error('Sign-out request failed; clearing this browser anyway', err)
    } finally {
      // Unconditional: a failed request must never leave the browser holding a
      // live token. Signing out on a shared machine and staying signed in is
      // the failure this ordering exists to prevent.
      try {
        await global().clearAuth()
        if (navigate) {
          await navigate('/')
        }
      } finally {
        set({ isLoggingOut: false })
      }
    }

    if (serverLogoutFailed) {
      throw new Error(
        'You have been signed out on this device, but the server could not be reached. ' +
        'If you are on a shared computer, sign in again and sign out to fully revoke access.'
      )
    }
  },

  initAuth: async () => global().initAuth(),

  clearError: () => set({ error: null }),
}))

// Keep the mirrored fields in step with the global auth store.
useGlobalAuthStore.subscribe((state) => {
  useAuthStore.setState({
    user: state.user as User | null,
    isAuthenticated: state.isAuthenticated,
    initialized: state.initialized,
  })
})
