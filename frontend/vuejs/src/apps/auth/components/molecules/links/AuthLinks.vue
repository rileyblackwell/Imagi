<!-- The way to the other form, in quiet muted text with the link in the text
     colour on a hairline underline (.af-link in apps/auth/styles/auth-frame.css). -->
<template>
  <div class="text-center">
    <p class="m-0 text-[14px] leading-[1.5] text-sl-muted">
      <template v-if="isLoginPage">
        New to Imagi?
        <router-link to="/auth/register" class="af-link ml-1">
          Create an account
        </router-link>
      </template>
      <template v-else>
        Already have an account?
        <router-link to="/auth/signin" class="af-link ml-1">
          Sign in here
        </router-link>
      </template>
    </p>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import '@/apps/auth/styles/auth-frame.css'

const route = useRoute()
const isLoginPage = computed(() => route.path === '/auth/signin')
</script>
