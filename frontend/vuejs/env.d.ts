/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Origin of the Django API in production, e.g. https://api.example.com. */
  readonly VITE_API_ORIGIN?: string
}

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  // eslint-disable-next-line @typescript-eslint/no-empty-object-type
  const component: DefineComponent<{}, {}, any>
  export default component
}
