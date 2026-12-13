<template>
  <div class="space-y-6">
    <!-- Google first, then the hairline "or", then username and password -->
    <GoogleSignInButton id="login-google" :disabled="authStore.loading || isSubmitting" />
    <AuthDivider />

    <Form v-slot="{ submitCount }" class="space-y-5" @submit="onSubmit">
      <!-- Username input with premium styling -->
      <div class="relative group">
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
      </div>

      <!-- Password input with premium styling -->
      <div class="relative group">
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
      </div>

      <!-- Error message display -->
      <div class="space-y-5 pt-2">
        <transition v-bind="fadeUp">
          <div v-if="serverError"
               role="alert"
               class="p-4 rounded-xl border border-red-500/20 dark:border-red-400/25 bg-red-50 dark:bg-red-500/10 backdrop-blur-sm transition-colors duration-300">
            <div class="flex items-center gap-3">
              <div class="w-8 h-8 rounded-lg bg-red-100 dark:bg-red-500/20 border border-red-200 dark:border-red-500/30 flex items-center justify-center flex-shrink-0 transition-colors duration-300">
                <i class="fas fa-exclamation-triangle text-red-600 dark:text-red-400 text-sm transition-colors duration-300"></i>
              </div>
              <p class="text-sm font-medium text-red-600 dark:text-red-400 whitespace-pre-line transition-colors duration-300">
                {{ serverError }}
              </p>
            </div>
          </div>
        </transition>

        <!-- Premium gradient button -->
        <GradientButton
          id="login-submit"
          type="submit"
          :disabled="authStore.loading || isSubmitting"
          :loading="authStore.loading || isSubmitting"
          loading-text="Signing in..."
          class="w-full"
        >
          Sign In
        </GradientButton>
      </div>
    </Form>

    <!-- Auth Links -->
    <div class="text-center pt-2">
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
  GradientButton,
  AuthLinks
} from '@/apps/auth/components'

const { authStore, serverError, isSubmitting, onSubmit } = useSignInForm()
// Error messages fade up into place. `!` because the server-error box carries
// its own transition-colors, which the enter/leave transition must replace.
const fadeUp = {
  enterActiveClass: '![transition:all_0.4s_cubic-bezier(0.4,0,0.2,1)] motion-reduce:![transition:none]',
  leaveActiveClass: '![transition:all_0.4s_cubic-bezier(0.4,0,0.2,1)] motion-reduce:![transition:none]',
  enterFromClass: 'opacity-0 translate-y-[10px] motion-reduce:transform-none',
  leaveToClass: 'opacity-0 translate-y-[10px] motion-reduce:transform-none',
}
</script>
