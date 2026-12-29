<template>
  <div class="grid gap-5">
    <!-- Google first, then the hairline "or", then username and password -->
    <GoogleSignInButton id="login-google" :disabled="authStore.loading || isSubmitting" />
    <AuthDivider />

    <Form v-slot="{ submitCount }" class="grid gap-4" @submit="onSubmit">
      <Field name="username" rules="login_username" :validateOnBlur="false" v-slot="{ errorMessage, field }">
        <FormInput
          id="login-username"
          :modelValue="field.value || ''"
          @update:modelValue="field.onChange"
          @blur="field.onBlur"
          name="username"
          label="Username"
          icon="fas fa-user"
          autocomplete="username"
          placeholder="Enter your username"
          :disabled="authStore.loading || isSubmitting"
          :hasError="!!errorMessage && submitCount> 0"
        />
      </Field>

      <Field name="password" rules="login_password" :validateOnBlur="false" v-slot="{ errorMessage, field }">
        <PasswordInput
          id="login-password"
          :modelValue="field.value || ''"
          @update:modelValue="field.onChange"
          @blur="field.onBlur"
          name="password"
          label="Password"
          autocomplete="current-password"
          placeholder="Enter your password"
          :disabled="authStore.loading || isSubmitting"
          :hasError="!!errorMessage && submitCount> 0"
        />
      </Field>

      <!-- The server's message, then the ink submit pill -->
      <div class="grid gap-4 pt-1">
        <transition v-bind="fadeUp">
          <div v-if="serverError" role="alert" class="af-alert">
            <p class="m-0">{{ serverError }}</p>
          </div>
        </transition>

        <button
          id="login-submit"
          type="submit"
          :disabled="authStore.loading || isSubmitting"
          :aria-busy="authStore.loading || isSubmitting || undefined"
          class="btn w-full"
        >
          {{ authStore.loading || isSubmitting ? 'Signing in...' : 'Sign In' }}
        </button>
      </div>
    </Form>

    <!-- The way to register, on the card's foot row -->
    <div class="auth-foot">
      <AuthLinks />
    </div>
  </div>
</template>

<script setup lang="ts">
import { Form, Field } from 'vee-validate'
import { useSignInForm } from '@/apps/auth/composables/useSignInForm'

import {
  GoogleSignInButton,
  AuthDivider,
  PasswordInput,
  FormInput,
  AuthLinks
} from '@/apps/auth/components'

const { authStore, serverError, isSubmitting, onSubmit } = useSignInForm()
// Error messages fade up into place. `!` so the enter/leave transition wins
// over any transition the message carries on its own.
const fadeUp = {
  enterActiveClass: '![transition:all_0.4s_cubic-bezier(0.4,0,0.2,1)] motion-reduce:![transition:none]',
  leaveActiveClass: '![transition:all_0.4s_cubic-bezier(0.4,0,0.2,1)] motion-reduce:![transition:none]',
  enterFromClass: 'opacity-0 translate-y-[10px] motion-reduce:transform-none',
  leaveToClass: 'opacity-0 translate-y-[10px] motion-reduce:transform-none',
}
</script>
