import { createRouter, createWebHistory } from 'vue-router'
import type { RouteLocationNormalized, RouteLocationRaw } from 'vue-router'
import { useAuthStore } from '@/shared/stores/auth'
import homeRoutes from '@/apps/home/router'
import authRoutes from '@/apps/auth/router'
import paymentsRoutes from '@/apps/payments/router'
import buildRoutes from '@/apps/imagi/build/router'
import projectManagerRoutes from '@/apps/imagi/project-manager/router'
import docsRoutes from '@/apps/docs/router'
import settingsRoutes from '@/apps/settings/router'
import { peekPendingIdea } from '@/apps/home/utils/pendingIdea'
import { resolveAiSetupRedirect } from '@/apps/settings/utils/aiSetup'
import { useAIAccountsStore } from '@/apps/imagi/build/stores/aiAccountsStore'

/**
 * Riley's rule: the create-an-app page is reached only from the projects page
 * (its Create new app button). Any other way in (a saved link, the docs, the
 * back button from a workspace, a reload) lands on the projects page instead,
 * so opening Imagi always shows Connect your AI or Projects first.
 *
 * The exception, also Riley's: an idea typed into a home page prompt opens the
 * create page, which takes the idea and fills itself in. The idea is used up
 * there, so the next visit follows the rule again.
 */
const CREATE_PAGE_FROM = new Set(['projects', 'project-create'])

export function createPageRedirect(
  to: Pick<RouteLocationNormalized, 'name'>,
  from: Pick<RouteLocationNormalized, 'name'>,
): RouteLocationRaw | null {
  if (to.name !== 'project-create') return null
  if (typeof from.name === 'string' && CREATE_PAGE_FROM.has(from.name)) return null
  if (peekPendingIdea()) return null
  return { name: 'projects' }
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    ...homeRoutes,
    ...authRoutes,
    ...paymentsRoutes,
    ...buildRoutes,
    ...projectManagerRoutes,
    ...docsRoutes,
    ...settingsRoutes,
    // Anything no route matches gets a page that says so, not a blank screen.
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/apps/home/views/NotFound.vue'),
      meta: {
        requiresAuth: false,
        title: 'Page not found',
        description: 'This page isn’t on Imagi. Head home or read the docs.',
      },
    },
  ],
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    }
    return { top: 0 }
  }
})

/**
 * One auth guard for the whole app.
 *
 * Forty routes declare `meta.requiresAuth`, but the only thing enforcing it
 * used to be an onMounted check inside DashboardLayout — which just two of
 * those routes render inside. The rest either checked for themselves or, in the
 * case of the old tool workspaces, returned early from their loader and sat
 * on an empty page forever. Now the flag means the same thing everywhere.
 *
 * The auth store reads its token from localStorage synchronously when it is
 * created, so `isAuthenticated` is already correct on the first navigation.
 */
router.beforeEach(async (to, from) => {
  if (!to.meta.requiresAuth) return true
  const auth = useAuthStore()
  if (!auth.isAuthenticated) return { name: 'login', query: { redirect: to.fullPath } }
  // On the way into the product, the "Connect your AI accounts" screen comes
  // first, unless they have already connected an AI account or have continued
  // past it once (apps/settings/utils/aiSetup).
  const redirect = await resolveAiSetupRedirect(to, auth, async () => {
    const accounts = useAIAccountsStore()
    await accounts.fetchConnected()
    return Array.isArray(accounts.connected) && accounts.connected.length > 0
  })
  if (redirect) return redirect
  return createPageRedirect(to, from) ?? true
})

import { applyRouteHead } from './documentHead'

router.afterEach((to) => {
  applyRouteHead(to.meta, to.name)
})

export { applyRouteHead }
export default router
