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
      description: 'Imagi is an open-source AI app builder. Describe a website or web app and watch it get built, free. Bringing your own AI accounts and simple deploys are coming soon.'
    }
  },
  {
    path: '/about',
    name: 'about',
    component: About,
    meta: {
      requiresAuth: false,
      title: 'About',
      description: 'Why Imagi is open source, how it turns a plain-language brief into a real Vue and Django web app, and where it is headed: your own AI accounts and simple deploys.'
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
