import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import router from '@/router/index'
import axios from 'axios'
import type { AxiosInstance } from 'axios'
import { validationPlugin } from '@/apps/auth/plugins/validation'
import config from '@/shared/config'
import { useAuthStore } from '@/shared/stores/auth'
import { installSessionExpiryHandler } from '@/shared/services/sessionExpiry'

// Every button's look. Before Tailwind, so a page can place one with utilities.
import '@/shared/styles/buttons.css'
// Import Tailwind styles
import 'tailwindcss/tailwind.css'

// What every page shares: canvas, motion, focus outline, entrances
import '@/shared/styles/tokens.css'
// Frame, Imagi's look: every token, the type and the shared page pieces
import '@/shared/styles/frame.css'
// The top bar's liquid glass, and the same lit lower edge for boxes on a page
import '@/shared/styles/nav-glass.css'
import '@/shared/styles/lit-edge.css'

// Note: icons are rendered as <i class="fas fa-…"> against the Font Awesome
// stylesheet loaded in index.html. The Vue component packages were registered
// here for a <font-awesome-icon> that no template ever used, so they and their
// ten-icon library are gone.

// Configure axios
axios.defaults.baseURL = config.apiUrl
axios.defaults.withCredentials = true
axios.defaults.headers.common['X-Requested-With'] = 'XMLHttpRequest'

// Type augmentation for Vue
declare module '@vue/runtime-core' {
  interface ComponentCustomProperties {
    $axios: AxiosInstance;
  }
}

// Create Vue app instance
const app = createApp(App)
const pinia = createPinia()

// Add global properties
app.config.globalProperties.$axios = axios

// Use plugins
app.use(pinia)
app.use(router)
app.use(validationPlugin)

// A sign-in the server no longer accepts goes back to the sign-in page
// instead of leaving every request on the page failing.
installSessionExpiryHandler(router, () => useAuthStore())

// Mount app
app.mount('#app')
