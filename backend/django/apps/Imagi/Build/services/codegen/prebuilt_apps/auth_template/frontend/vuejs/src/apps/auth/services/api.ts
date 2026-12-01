import api from '@/shared/services/api'
import type {
  LoginCredentials,
  AuthResponse,
  UserRegistrationData
} from '@/apps/auth/types/auth'

// API Configuration
const API_PATH = '/v1/auth'

// Helper function to get CSRF token from cookies
function getCookie(name: string): string | null {
  let cookieValue = null
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';')
    for (const rawCookie of cookies) {
      const cookie = rawCookie.trim()
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1))
        break
      }
    }
  }
  return cookieValue
}

let logoutPromise: Promise<any> | null = null

export const AuthAPI = {
  formatFieldErrors(detail: Record<string, unknown>): string {
    const fieldMessages: string[] = []
    for (const [field, message] of Object.entries(detail)) {
      const normalizedMessage = Array.isArray(message) ? message[0] : message
      if (field === 'non_field_errors' || field === 'error') {
        fieldMessages.push(String(normalizedMessage))
      } else if (field === 'username') {
        fieldMessages.push(`Username: ${normalizedMessage}`)
      } else if (field === 'password') {
        fieldMessages.push(`Password: ${normalizedMessage}`)
      } else if (field === 'email') {
        fieldMessages.push(`Email: ${normalizedMessage}`)
      } else {
        fieldMessages.push(`${field.replace(/_/g, ' ')}: ${normalizedMessage}`)
      }
    }
    return fieldMessages.join('\n')
  },
  async getCSRFToken() {
    try {
      const response = await api.get(`${API_PATH}/csrf/`, {
        timeout: 30000,
        headers: {
          'X-Request-Type': 'csrf-token',
          'X-Frontend-Service': 'vue-frontend'
        }
      })
      return response
    } catch (error: any) {
      throw error
    }
  },

  async ensureCSRFToken(): Promise<string | null> {
    // A cross-origin API (an absolute baseURL on another site) plants its
    // csrftoken cookie on its own domain, which this page can never read.
    // There the server checks the request's Origin instead (api/csrf.py on
    // the server), so no token is needed.
    const base = api.defaults.baseURL || ''
    if (/^https?:\/\//.test(base) && new URL(base).origin !== window.location.origin) {
      return 'bypass'
    }

    let csrfToken = getCookie('csrftoken')
    
    if (!csrfToken) {
      try {
        await this.getCSRFToken()
        csrfToken = getCookie('csrftoken')
        
        if (!csrfToken) {
          throw new Error('Failed to obtain CSRF token')
        }
      } catch (error: any) {
        throw error
      }
    }
    
    return csrfToken
  },

  async login(credentials: LoginCredentials): Promise<{ data: AuthResponse }> {
    try {
      if (!credentials?.username || !credentials?.password) {
        throw new Error('Username and password are required')
      }

      const csrfToken = await this.ensureCSRFToken();
      if (!csrfToken) {
        throw new Error('Authentication error: Could not obtain security token');
      }
      
      const response = await api.post(`${API_PATH}/signin/`, credentials, {
        headers: csrfToken !== 'bypass' ? { 'X-CSRFToken': csrfToken } : {},
        timeout: 15000
      });

      if (!response.data) {
        throw new Error('Invalid server response: Empty response')
      }
      
      if (!response.data.token && !response.data.key) {
        throw new Error('Invalid server response: Missing token')
      }

      return { 
        data: {
          token: response.data.token || response.data.key,
          user: response.data.user || {}
        }
      }
    } catch (error: any) {
      if (error.response?.status === 400) {
        const errorData = error.response.data
        if (errorData?.detail && typeof errorData.detail === 'object') {
          throw new Error(this.formatFieldErrors(errorData.detail))
        }
        const errorMessage = errorData?.non_field_errors?.[0] || 
                           errorData?.detail || 
                           errorData?.error ||
                           'Invalid username or password'
        throw new Error(errorMessage)
      } else if (error.response?.status === 401) {
        throw new Error('Invalid username or password')
      } else if (error.response?.status === 429) {
        throw new Error('Too many login attempts. Please try again later.')
      } else if (error.response?.status >= 500) {
        throw new Error('Backend server error. Please try again later.')
      } else if (!error.response) {
        throw new Error('Network Error: Unable to connect to server')
      }
      
      throw error
    }
  },

  async register(userData: UserRegistrationData): Promise<{ data: AuthResponse }> {
    try {
      const csrfToken = await this.ensureCSRFToken()
      if (!csrfToken) {
        throw new Error('Registration error: Could not obtain security token')
      }
      
      if (!userData.username || userData.username.trim() === '') {
        throw new Error('Username is required')
      }
      
      if (!userData.password || userData.password.length < 8) {
        throw new Error('Password must be at least 8 characters long')
      }
      
      if (userData.password !== userData.password_confirmation) {
        throw new Error('Passwords do not match')
      }

      const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
      if (!userData.email || !emailRegex.test(userData.email)) {
        throw new Error('Please enter a valid email address')
      }
      
      const fullRequestUrl = `${API_PATH}/register/`;
      
      const headers: Record<string, string> = {
        'Accept': 'application/json',
        'Content-Type': 'application/json'
      };
      
      if (csrfToken && csrfToken !== 'bypass') {
        headers['X-CSRFToken'] = csrfToken;
      }
      
      // Only send fields that backend expects
      const registrationData = {
        username: userData.username,
        email: userData.email,
        password: userData.password,
        password_confirmation: userData.password_confirmation
      }
      
      const response = await api.post(fullRequestUrl, registrationData, {
        headers,
        timeout: 15000
      })
      
      return { 
        data: {
          token: response.data.token || response.data.key,
          user: response.data.user || {}
        }
      }
    } catch (error: any) {
      // Handle validation errors from server
      if (error.response?.status === 400) {
        const errorData = error.response.data
        
        // Handle field-specific errors
        if (errorData.username) {
          const usernameError = Array.isArray(errorData.username) ? errorData.username[0] : errorData.username
          throw new Error(`Username: ${usernameError}`)
        }
        if (errorData.email) {
          const emailError = Array.isArray(errorData.email) ? errorData.email[0] : errorData.email
          throw new Error(`Email: ${emailError}`)
        }
        if (errorData.password) {
          const passwordError = Array.isArray(errorData.password) ? errorData.password[0] : errorData.password
          throw new Error(`Password: ${passwordError}`)
        }
        if (errorData.password_confirmation) {
          const confirmError = Array.isArray(errorData.password_confirmation) ? errorData.password_confirmation[0] : errorData.password_confirmation
          throw new Error(`${confirmError}`)
        }
        if (errorData.non_field_errors) {
          const nonFieldError = Array.isArray(errorData.non_field_errors) ? errorData.non_field_errors[0] : errorData.non_field_errors
          throw new Error(nonFieldError)
        }
        if (errorData.error) {
          throw new Error(errorData.error)
        }
        if (errorData.detail) {
          const detail = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail)
          throw new Error(detail)
        }
        
        // If we have any error data, show it
        const firstKey = Object.keys(errorData)[0]
        if (firstKey) {
          const firstError = errorData[firstKey]
          const errorMsg = Array.isArray(firstError) ? firstError[0] : firstError
          throw new Error(`${firstKey}: ${errorMsg}`)
        }
        
        // Generic validation error
        throw new Error('Registration failed. Please check your input and try again.')
      }
      
      // Handle other HTTP errors
      if (error.response?.status === 409) {
        throw new Error('An account with this email or username already exists')
      }
      
      if (error.response?.status === 429) {
        throw new Error('Too many registration attempts. Please try again later.')
      }

      if (error.response?.status >= 500) {
        throw new Error('Backend server error. Please try again later.')
      }
      
      // Handle network errors
      if (!error.response) {
        throw new Error('Network Error: Unable to connect to server')
      }
      
      // Re-throw other errors
      throw error
    }
  },

  async logout(): Promise<void> {
    if (logoutPromise) {
      return logoutPromise
    }

    try {
      logoutPromise = api.post(`${API_PATH}/logout/`, {})
      await logoutPromise
    } finally {
      // Drop the stored credential whether or not the server call succeeded:
      // a failed request must not leave a usable token in localStorage. The
      // error still propagates so the caller can tell the user the
      // server-side token may not have been revoked.
      localStorage.removeItem('token')
      // The shared API client will handle removing the Authorization header
      logoutPromise = null
    }
  }
}
