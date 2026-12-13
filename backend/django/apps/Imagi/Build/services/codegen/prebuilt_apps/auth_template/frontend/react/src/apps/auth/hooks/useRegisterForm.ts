import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { useAuthStore } from '../stores/index'
import { formatAuthError, validateRegisterForm, type FieldErrors } from '../utils/validation'
import type { RegisterFormValues } from '../types/form'

interface RegisterFormOptions {
  /** Whether the form carries a terms-of-service checkbox that must be ticked. */
  requireTerms?: boolean
}

type RegisterFields = 'username' | 'email' | 'password' | 'password_confirmation'

/**
 * Everything the register page does, apart from how it looks.
 *
 * Kept out of the view so the page's markup and styles can be redesigned
 * freely without touching account creation itself.
 */
export function useRegisterForm({ requireTerms = true }: RegisterFormOptions = {}) {
  const navigate = useNavigate()
  const loading = useAuthStore((s) => s.loading)
  const register = useAuthStore((s) => s.register)
  const clearError = useAuthStore((s) => s.clearError)
  const [values, setValues] = useState<Record<RegisterFields, string> & { agreeToTerms: boolean }>({
    username: '',
    email: '',
    password: '',
    password_confirmation: '',
    agreeToTerms: false,
  })
  // Field messages show only after the first submit, like the sign-in page.
  const [submitted, setSubmitted] = useState(false)
  const [serverError, setServerError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Clear any auth errors when the page goes away
  useEffect(() => () => clearError(), [clearError])

  const errors: FieldErrors = submitted ? validateRegisterForm(values) : {}

  const setField = (field: RegisterFields) => (value: string) =>
    setValues((current) => ({ ...current, [field]: value }))
  const setAgreeToTerms = (agreeToTerms: boolean) =>
    setValues((current) => ({ ...current, agreeToTerms }))

  const onSubmit = async (event?: FormEvent) => {
    event?.preventDefault()
    setSubmitted(true)
    setServerError('')

    const formValues: RegisterFormValues = values
    if (Object.keys(validateRegisterForm(formValues)).length > 0) return

    setIsSubmitting(true)

    try {
      const username = formValues.username?.trim()
      const email = formValues.email?.trim()
      const password = formValues.password
      const passwordConfirmation = formValues.password_confirmation
      const agreeToTerms = formValues.agreeToTerms === true

      if (!username || !email || !password) {
        setServerError('Please fill in all required fields')
        return
      }

      if (requireTerms && !agreeToTerms) {
        setServerError('You must accept the Terms of Service and Privacy Policy to continue')
        return
      }

      if (password !== passwordConfirmation) {
        setServerError('Passwords do not match')
        return
      }

      if (password.length < 8) {
        setServerError('Password must be at least 8 characters long')
        return
      }

      document.body.style.cursor = 'wait'

      await register({
        username,
        email,
        password,
        password_confirmation: passwordConfirmation ?? '',
        terms_accepted: agreeToTerms
      })

      await navigate('/')
    } catch (error: unknown) {
      setServerError(formatAuthError(error))
    } finally {
      setIsSubmitting(false)
      document.body.style.cursor = 'default'
    }
  }

  return {
    values,
    setField,
    setAgreeToTerms,
    errors,
    serverError,
    isSubmitting,
    busy: loading || isSubmitting,
    onSubmit,
  }
}
