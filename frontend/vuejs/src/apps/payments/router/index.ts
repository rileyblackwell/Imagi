import type { RouteRecordRaw } from 'vue-router'
import PricingView from '../views/PricingView.vue'

export const routes: RouteRecordRaw[] = [
  {
    path: '/payments',
    redirect: '/payments/pricing'
  },
  {
    path: '/payments/pricing',
    name: 'Pricing',
    component: PricingView,
    meta: {
      requiresAuth: false,
      title: 'Pricing',
      description: 'Imagi is free to build, with simple monthly plans to put your apps online: Free, $10, $25 and $100 a month.'
    }
  },
  // Where Stripe Checkout sends people back to.
  {
    path: '/payments/success',
    name: 'PaymentSuccess',
    component: () => import('../views/PaymentSuccessView.vue'),
    meta: {
      requiresAuth: true,
      title: 'Payment successful'
    }
  },
  {
    path: '/payments/cancel',
    name: 'PaymentCancel',
    component: () => import('../views/PaymentCancelView.vue'),
    meta: {
      requiresAuth: true,
      title: 'Payment cancelled'
    }
  },
  // The short address people type for pricing.
  { path: '/pricing', redirect: '/payments/pricing' },
  { path: '/payments/checkout', redirect: '/payments/pricing' }
]

export default routes 