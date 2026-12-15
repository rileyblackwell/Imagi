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
      description: 'Imagi is the open source way to build and deploy apps. Describe a website or web app, build it free with the AI you already use, and put it online in one click.'
    }
  },
  {
    path: '/about',
    name: 'about',
    component: About,
    meta: {
      requiresAuth: false,
      title: 'About',
      description: 'Why Imagi is open source, how you build a real web app with the AI you already use, and how one click puts it online.'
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
      description: 'Terms governing your use of Imagi, ownership of your generated code and content, connected services, and plans.'
    }
  }
]

export { routes }
export default routes
