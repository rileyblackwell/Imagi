import type { RouteRecordRaw } from 'vue-router'

/**
 * The first-time screen for connecting AI accounts.
 *
 * `/imagi/connect` sits under /imagi because it is the way into the product:
 * the router guard (see utils/aiSetup.ts) sends people there before the
 * projects page until they have continued past it once.
 */
const routes: RouteRecordRaw[] = [
  {
    path: '/imagi/connect',
    name: 'ai-setup',
    component: () => import('../views/AiSetup.vue'),
    meta: {
      requiresAuth: true,
      title: 'Connect your AI accounts',
      description: 'Connect your ChatGPT or Gemini plan so Imagi can build with it.'
    }
  }
]

export default routes
