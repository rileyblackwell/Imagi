import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/auth',
    component: () => import('../layouts/AuthLayout.vue'),
    children: [
      {
        path: 'signin',
        name: 'login',
        component: () => import('../views/Login.vue'),
        meta: {
          requiresAuth: false,
          layout: 'auth',
          title: 'Welcome back',
          subtitle: 'Sign in to continue building',
          description: 'Sign in to your Imagi account to open your projects and continue building and running your business.',
          badge: 'Secure Login',
          mainText: 'Looking to create an account?',
          mainLinkPath: '/auth/register',
          mainLinkText: 'Sign up'
        }
      },
      {
        path: 'register',
        name: 'register',
        component: () => import('../views/Register.vue'),
        meta: {
          requiresAuth: false,
          layout: 'auth',
          title: 'Create your account',
          subtitle: 'Start building your next great idea',
          description: 'Create a free Imagi account with $20/week of AI usage to build your web app.',
          badge: 'Get Started',
          mainText: 'Already have an account?',
          mainLinkPath: '/auth/signin',
          mainLinkText: 'Sign in'
        }
      }
    ]
  }
]

export { routes }
export default routes
