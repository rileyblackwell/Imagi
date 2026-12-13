import type { RouteObject } from 'react-router'
import { brand } from '../brand'
import AuthLayout from '../layouts/AuthLayout'
import Login from '../views/Login'
import Register from '../views/Register'

const routes: RouteObject[] = [
  {
    path: '/auth',
    element: <AuthLayout />,
    children: [
      {
        path: 'signin',
        id: 'login',
        element: <Login />,
        handle: {
          requiresAuth: false,
          layout: 'auth',
          title: brand.signIn.title,
          subtitle: brand.signIn.subtitle
        }
      },
      {
        path: 'register',
        id: 'register',
        element: <Register />,
        handle: {
          requiresAuth: false,
          layout: 'auth',
          title: brand.register.title,
          subtitle: brand.register.subtitle
        }
      }
    ]
  }
]

export { routes }
export default routes
