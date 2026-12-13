import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { useAuthStore } from '../stores/index'
import { formatAuthError } from '../utils/validation'
import { safeRedirect } from '../utils/redirect'
import type { LoginFormValues } from '../types/form'

/**
 * Everything the sign-in page does, apart from how it looks.
 *
 * Kept out of the view so the page's markup and styles can be redesigned
 * freely without touching the sign-in flow itself.
 */
export function useSignInForm() {
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const loading = useAuthStore((s) => s.loading)
  const login = useAuthStore((s) => s.login)
  const clearError = useAuthStore((s) => s.clearError)
  const [values, setValues] = useState<Required<Pick<LoginFormValues, 'username' | 'password'>>>({
    username: '',
    password: '',
  })
  const [serverError, setServerError] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)

  // Clear any auth errors when the page goes away
  useEffect(() => () => clearError(), [clearError])

  const setField = (field: keyof typeof values) => (value: string) =>
    setValues((current) => ({ ...current, [field]: value }))

  const onSubmit = async (event?: FormEvent) => {
    event?.preventDefault()
    setServerError('')
    setIsSubmitting(true)

    try {
      const username = values.username?.trim()
      // Never trimmed: spaces are legal in a password, and registration keeps
      // them, so trimming here would lock those accounts out.
      const password = values.password

      if (!username || !password) {
        setServerError('Username and password are required')
        return
      }

      document.body.style.cursor = 'wait'

      await login({ username, password })

      // Back to the page that asked for sign-in, if it is one of ours.
      await navigate(safeRedirect(searchParams.get('redirect')))
    } catch (error: unknown) {
      setServerError(formatAuthError(error))
    } finally {
      setIsSubmitting(false)
      document.body.style.cursor = 'default'
    }
  }

  return { values, setField, serverError, isSubmitting, busy: loading || isSubmitting, onSubmit }
}
