import type { RouteRecordRaw } from 'vue-router'

// Views
import DocsIntroduction from '../views/DocsIntroduction.vue'

const routes: RouteRecordRaw[] = [
  {
    path: '/docs',
    name: 'docs',
    component: DocsIntroduction,
    meta: {
      requiresAuth: false,
      title: 'Documentation',
      description: 'Learn how Imagi helps you describe and build your web application with AI agents, then run it as a business.'
    }
  },
  {
    path: '/docs/building',
    name: 'docs-building',
    component: () => import('../views/DocsBuildingWithAI.vue'),
    meta: {
      requiresAuth: false,
      title: 'Building with AI',
      description: 'Create a project, chat with the coordinator and parallel threads, preview changes live, and restore checkpoints.'
    }
  },
  {
    path: '/docs/running-your-business',
    name: 'docs-running-your-business',
    component: () => import('../views/DocsRunningYourBusiness.vue'),
    meta: {
      requiresAuth: false,
      title: 'Running Your Business',
      description: 'Use Sell, Market, and Operate inside your Imagi project to take Stripe payments, send campaigns, and monitor operations.'
    }
  },
  {
    path: '/docs/models',
    name: 'docs-models',
    component: () => import('../views/DocsModels.vue'),
    meta: {
      requiresAuth: false,
      title: 'Models & Reasoning',
      description: 'Compare Claude and OpenAI models, speed modes, and reasoning effort levels in the Imagi Build workspace.'
    }
  },
  {
    path: '/docs/plans',
    name: 'docs-plans',
    component: () => import('../views/DocsPlansAndUsage.vue'),
    meta: {
      requiresAuth: false,
      title: 'Plans & Usage',
      description: 'How Imagi’s free plan and $20 rolling weekly AI usage allowance work with zero markup on provider pricing.'
    }
  }
]

export { routes }
export default routes
