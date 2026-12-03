import type { RouteRecordRaw } from 'vue-router'
import Home from '@/apps/home/views/Home.vue'
import About from '@/apps/home/views/About.vue'
import Privacy from '@/apps/home/views/PrivacyPolicy.vue'
import Terms from '@/apps/home/views/TermsOfService.vue'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'home',
    component: Home,
    meta: {
      requiresAuth: false,
      title: 'Home',
      description: 'Go from idea to app to business. Describe what you want, and Imagi builds your web app while you watch alongside tools to sell, market, and operate.'
    }
  },
  {
    path: '/about',
    name: 'about',
    component: About,
    meta: {
      requiresAuth: false,
      title: 'About',
      description: 'How Imagi takes an idea from a plain-language brief to a live Vue and Django web app with built-in tools to run your business.'
    }
  },
  {
    path: '/privacy',
    name: 'privacy',
    component: Privacy,
    meta: {
      requiresAuth: false,
      title: 'Privacy Policy',
      description: 'How Imagi collects, stores, secures, and protects your account, project code, and connected business data.'
    }
  },
  {
    path: '/terms',
    name: 'terms',
    component: Terms,
    meta: {
      requiresAuth: false,
      title: 'Terms of Service',
      description: 'Terms governing your use of Imagi, ownership of your generated code and content, connected services, and the free plan.'
    }
  }
]

export { routes }
export default routes
