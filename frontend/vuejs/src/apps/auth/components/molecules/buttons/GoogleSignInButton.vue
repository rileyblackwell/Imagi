<!-- Continue with Google: the outline pill above the username and password
     form on sign-in and register. It is never the lit button; the form's own
     submit keeps that.

     Google sign-in isn't set up on the server yet, so today a press asks the
     server (POST /v1/auth/google/), gets a 503 with a plain sentence, and
     shows that sentence under the button. Once the server answers with a
     token, the press signs the person in like the form does.

     The mark's four fills are Google's own brand colours, the one place the
     app draws literal colours: the mark must not be recoloured. -->
<template>
  <div>
    <button
      :id="id"
      type="button"
      class="w-full inline-flex items-center justify-center gap-3 h-[3.25rem] px-6 rounded-full
             border border-sl-line-strong bg-sl-chip-bg text-sl-text text-[0.9375rem] font-semibold
             [transition:background-color_0.2s_ease,border-color_0.2s_ease]
             hover:enabled:bg-sl-chip-bg-hover hover:enabled:border-sl-text
             disabled:opacity-60 disabled:cursor-not-allowed focus-ring"
      :disabled="pending || disabled"
      :aria-busy="pending ? 'true' : undefined"
      @click="continueWithGoogle"
    >
      <svg class="w-[18px] h-[18px] shrink-0" viewBox="0 0 48 48" aria-hidden="true">
        <path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z" />
        <path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z" />
        <path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z" />
        <path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z" />
      </svg>
      <span>{{ pending ? 'Checking…' : 'Continue with Google' }}</span>
    </button>

    <p
      v-if="message"
      :id="`${id}-message`"
      role="status"
      class="mt-3 mb-0 text-center text-[0.875rem] leading-[1.5] text-sl-muted text-pretty"
    >{{ message }}</p>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { GoogleSignInAPI } from '@/apps/auth/services/googleSignIn'
import { useAuthStore } from '@/shared/stores/auth'
import { safeRedirect } from '@/apps/auth/utils/redirect'

withDefaults(
  defineProps<{
    id?: string
    /** Off while the form beside it is busy. */
    disabled?: boolean
  }>(),
  { id: 'google-signin', disabled: false }
)

const FALLBACK = "Google sign-in isn't set up yet. Use your username and password for now."

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const pending = ref(false)
const message = ref('')

async function continueWithGoogle() {
  if (pending.value) return
  pending.value = true
  message.value = ''
  try {
    const { data } = await GoogleSignInAPI.signIn()
    if (!data?.token) {
      message.value = FALLBACK
      return
    }
    authStore.setAuthState(data.user, data.token)
    await router.push(safeRedirect(route?.query?.redirect))
  } catch (error: unknown) {
    const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail
    message.value = typeof detail === 'string' && detail.trim() ? detail : FALLBACK
  } finally {
    pending.value = false
  }
}
</script>
