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
      description: 'Learn how to build your app with Imagi using your own AI, then put it online.'
    }
  },
  {
    path: '/docs/building',
    name: 'docs-building',
    component: () => import('../views/DocsBuildingWithAI.vue'),
    meta: {
      requiresAuth: false,
      title: 'Building with AI',
      description: 'Create a project, chat with the coordinator and parallel threads, preview changes live, restore checkpoints, and put your app online.'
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
      description: 'Imagi’s four plans, Free, Hobby, Pro and Max: free to build, pay to deploy, plus how AI usage works.'
    }
  }
]

export { routes }
export default routes
