import type { RegisterFormValues } from '../types/form'

// Field rules for the register form. Each returns a message, or '' when the
// value is fine. The sign-in form has no field rules: the server decides.

export const emailError = (value: string): string => {
  if (value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) {
    return 'Please enter a valid email address'
  }
  return ''
}

// Username validation - must be at least 3 characters, alphanumeric with underscores allowed
export const usernameError = (value: string): string => {
  if (!value) return ''
  if (value.length < 3) return 'Username must be at least 3 characters'
  if (value.length > 150) return 'Username must be less than 150 characters'
  if (!/^[a-zA-Z0-9_]+$/.test(value)) return 'Username can only contain letters, numbers, and underscores'
  return ''
}

// Registration specific password validation (the checklist under the field
// shows the same rules as you type)
export const registrationPasswordError = (value: string): string => {
  if (value && value.length < 8) return 'Password must be at least 8 characters'
  if (value && !/[A-Z]/.test(value)) return 'Password must contain at least one uppercase letter'
  if (value && !/[a-z]/.test(value)) return 'Password must contain at least one lowercase letter'
  if (value && !/[0-9]/.test(value)) return 'Password must contain at least one number'
  return ''
}

export const passwordConfirmationError = (value: string, target: string): string => {
  if (value && target && value !== target) {
    return 'Passwords must match'
  }
  return ''
}

export type FieldErrors = Partial<Record<'username' | 'email' | 'password' | 'password_confirmation', string>>

/** Every register-form problem, keyed by field. Empty when the form is fine. */
export const validateRegisterForm = (values: RegisterFormValues): FieldErrors => {
  const errors: FieldErrors = {}
  const username = values.username ?? ''
  const email = values.email ?? ''
  const password = values.password ?? ''
  const confirmation = values.password_confirmation ?? ''

  const usernameProblem = username ? usernameError(username) : 'Username is required'
  if (usernameProblem) errors.username = usernameProblem
  const emailProblem = email ? emailError(email) : 'Email is required'
  if (emailProblem) errors.email = emailProblem
  const passwordProblem = password ? registrationPasswordError(password) : 'Password is required'
  if (passwordProblem) errors.password = passwordProblem
  const confirmationProblem = confirmation
    ? passwordConfirmationError(confirmation, password)
    : 'Please confirm your password'
  if (confirmationProblem) errors.password_confirmation = confirmationProblem
  return errors
}

// Expand error messages to include login-specific messages
const errorMessages = {
  // Registration errors
  'This username is already taken. Please choose another one.': 'This username is already taken. Please try another one.',
  'A user is already registered with this e-mail address.': 'This email is already registered. Please use another one or sign in.',
  'Password must be at least 8 characters long': 'Password must be at least 8 characters long.',
  'Passwords don\'t match': 'Passwords don\'t match. Please make sure they are identical.',
  'Unable to complete registration. Please try again.': 'Unable to complete registration. Please try again.',
  'Registration failed': 'Registration failed due to a backend error. Please try again.',
  
  // Login errors
  'No account found with this username': 'No account found with this username. Please check your spelling or create an account.',
  'Invalid password. Please try again': 'Incorrect password. Please try again.',
  'This account has been disabled': 'This account has been disabled. Please contact support.',
  'Unable to log in with provided credentials.': 'Invalid username or password. Please try again.',
  'Invalid login credentials': 'Invalid username or password. Please try again.',
  'Username is required': 'Username is required.',
  'Password is required': 'Password is required.',
  'Not found.': 'Account not found. Please check your username.',
  'Authentication credentials were not provided.': 'Please enter your login credentials.',
  'Invalid credentials': 'Username or password is incorrect.',
  'Login failed. Please try again later': 'Login failed. Please try again later.',
  'Login failed: No token received': 'Unable to log in. Please try again.',
  'Network Error': 'Unable to connect to server. Please check your internet connection.',
  'Network Error: Unable to connect to server': 'Unable to reach the backend server. Please check your connection.',
  'Login failed: Please try again': 'Login failed. Please try again later.',
  'Login failed: Invalid response format': 'Unable to complete login. Please try again.',
  'Invalid server response: Missing token': 'Unable to complete login. Please try again.',
  'Login failed': 'Login failed due to a backend error. Please try again.',
  'default': 'An unexpected error occurred. Please try again.'
} as const

export const formatAuthError = (error: unknown): string => {
  if (!error) return errorMessages.default
  
  if (error instanceof Error) {
    const message = error.message
    
    // Check if this is an axios error with a response
    const axiosError = error as any
    if (axiosError?.response?.data) {
      const responseData = axiosError.response.data
      const status = axiosError.response.status

      if (status >= 500) {
        return 'Backend server error. Please try again later.'
      }
      
      // Check for different error formats
      if (responseData.error) {
        return errorMessages[responseData.error as keyof typeof errorMessages] || responseData.error
      }
      
      if (responseData.detail) {
        if (typeof responseData.detail === 'object') {
          // Convert detailed validation errors to readable messages
          const fieldMessages = []
          
          for (const [field, message] of Object.entries(responseData.detail)) {
            const normalizedMessage = Array.isArray(message) ? message[0] : message
            if (field === 'non_field_errors' || field === 'error') {
              fieldMessages.push(normalizedMessage)
            } else {
              const fieldLabel = field.replace(/_/g, ' ')
              if (field === 'password') {
                fieldMessages.push(`Password: ${normalizedMessage}`)
              } else if (field === 'username') {
                fieldMessages.push(`Username: ${normalizedMessage}`)
              } else if (field === 'email') {
                fieldMessages.push(`Email: ${normalizedMessage}`)
              } else {
                fieldMessages.push(`${fieldLabel}: ${normalizedMessage}`)
              }
            }
          }
          
          return fieldMessages.join('\n')
        }
        
        return responseData.detail
      }
      
      // Handle non_field_errors array
      if (responseData.non_field_errors && Array.isArray(responseData.non_field_errors)) {
        return responseData.non_field_errors[0]
      }
    }
    
    // Check message against our known error messages
    const formattedMessage = errorMessages[message as keyof typeof errorMessages]
    return formattedMessage || message
  }
  
  // If error is just a string
  if (typeof error === 'string') {
    return errorMessages[error as keyof typeof errorMessages] || error
  }
  
  return errorMessages.default
}
