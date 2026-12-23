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

// Import Tailwind styles
import 'tailwindcss/tailwind.css'

// Material and motion the whole site shares: the crisp-card shadow ladder, the
// film grain, the page-load rise, and the surface variable focus rings offset
// against. Unscoped on purpose — a card in the project hub and a card on the
// pricing page are meant to cast the same shadow.
import '@/shared/styles/tokens.css'

// Design system for the public pages (home, about, pricing, docs, legal,
// auth). Scoped to `.editorial`, so the signed-in app is unaffected.
import '@/shared/styles/editorial.css'

// The Spotlight design system — the home and About pages so far, with more
// public pages moving onto it. Scoped to `.spotlight`, light and dark.
import '@/shared/styles/spotlight.css'
import '@/shared/styles/site-frame.css'

// The top bar's liquid glass
import '@/shared/styles/nav-glass.css'
// The same lit lower edge, for boxes on the page
import '@/shared/styles/lit-edge.css'
// Frame, the site's look: the home page (.frame-home) and every other page
// moved onto it (.frame-page).
import '@/shared/styles/frame.css'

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
