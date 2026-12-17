import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises, type VueWrapper } from '@vue/test-utils'

const { start, status, logs, action, pages } = vi.hoisted(() => ({
  start: vi.fn(),
  status: vi.fn(),
  logs: vi.fn(),
  action: vi.fn(),
  pages: vi.fn(),
}))

vi.mock('../../../../services/livePreviewService', async (importOriginal) => {
  const real = await importOriginal<typeof import('../../../../services/livePreviewService')>()
  return { ...real, LivePreviewService: { start, status, logs, action, mode: vi.fn() } }
})
vi.mock('../../../../services/deployService', () => ({
  DeployService: {
    status: vi.fn(() => Promise.resolve({ available: false, message: null, siteName: 'demo', deployment: null })),
    start: vi.fn(),
  },
  DeployUnavailableError: class extends Error {},
}))
vi.mock('../../../../services/previewService', () => ({
  PreviewService: { pages },
}))

import LivePreview from '../LivePreview.vue'

const ORIGIN = 'https://preview.example'
const SESSION = {
  running: true, mode: 'live', origin: ORIGIN, base: '/s/tok/', url: `${ORIGIN}/s/tok/`, cold: false,
}

const settle = async () => {
  await new Promise((r) => setTimeout(r, 5))
  await flushPromises()
}

describe('LivePreview', () => {
  let wrapper: VueWrapper

  function frameWindow() {
    return (wrapper.find('iframe').element as HTMLIFrameElement).contentWindow!
  }

  /** A message as the bridge in the iframe would post it. */
  async function fromApp(data: Record<string, unknown>, origin = ORIGIN, source: Window | null = frameWindow()) {
    window.dispatchEvent(new MessageEvent('message', { data: { source: 'imagi-preview', ...data }, origin, source }))
    await settle()
  }

  beforeEach(async () => {
    start.mockResolvedValue(SESSION)
    status.mockResolvedValue({ running: true, backend: { state: 'ready' }, frontend: { state: 'ready' } })
    pages.mockResolvedValue([])
    wrapper = mount(LivePreview, { props: { projectId: '7' }, attachTo: document.body })
    await settle()
    await fromApp({ type: 'ready', path: '/', title: 'Demo' })
  })

  afterEach(() => {
    wrapper.unmount()
    vi.clearAllMocks()
  })

  it('shows the app on the preview origin, sandboxed', () => {
    const frame = wrapper.find('iframe')
    expect(frame.attributes('src')).toBe(`${ORIGIN}/s/tok/`)
    expect(frame.attributes('sandbox')).toContain('allow-scripts')
    expect(frame.attributes('sandbox')).not.toContain('allow-top-navigation')
  })

  it('follows the app as it navigates', async () => {
    await fromApp({ type: 'nav', path: '/about', title: 'About', canGoBack: true, canGoForward: false })
    expect((wrapper.find('.lp-address-input').element as HTMLInputElement).value).toBe('About')
    expect(wrapper.find('button[aria-label=Back]').attributes('disabled')).toBeUndefined()
  })

  it('names the page and its section, never the path', async () => {
    pages.mockResolvedValue([
      { name: 'auth', title: 'Auth', pages: [{ title: 'Sign in', path: '/auth/signin' }, { title: 'Register', path: '/auth/register' }] },
      { name: 'home', title: 'Home', pages: [{ title: 'Home', path: '/' }, { title: 'Book', path: '/book' }] },
    ])
    await fromApp({ type: 'nav', path: '/auth/signin?next=%2F', canGoBack: true, canGoForward: false })
    const input = wrapper.find('.lp-address-input')
    expect((input.element as HTMLInputElement).value).toBe('Sign in')
    expect(wrapper.find('[data-testid=address-section]').text()).toContain('Auth')

    // The list of pages shows names alone, grouped by section.
    await input.trigger('focus')
    await settle()
    const list = wrapper.find('#lp-suggestions').text()
    expect(list).toContain('Register')
    expect(list).toContain('Book')
    expect(list).not.toContain('/auth')
    expect(list).not.toContain('/book')
    // A narrow Frame panel, not the full width of the bar.
    const menu = wrapper.find('[data-testid=page-menu]')
    expect(menu.classes()).toContain('w-72')
    expect(menu.classes()).not.toContain('right-0')
    expect(menu.find('[aria-current=page]').text()).toContain('Sign in')
  })

  it('goes to the page whose name you type', async () => {
    pages.mockResolvedValue([
      { name: 'home', title: 'Home', pages: [{ title: 'Home', path: '/' }, { title: 'Book a table', path: '/book-a-table' }] },
    ])
    const post = vi.spyOn(frameWindow(), 'postMessage')
    const input = wrapper.find('.lp-address-input')
    await input.trigger('focus')
    await settle()
    await input.setValue('book')
    await input.trigger('keydown', { key: 'Enter' })
    await input.trigger('blur')
    expect(post).toHaveBeenCalledWith({ target: 'imagi-preview', cmd: 'navigate', path: '/book-a-table' }, ORIGIN)
    expect((input.element as HTMLInputElement).value).toBe('Book a table')
  })

  it('gives a page no router lists a plain name', async () => {
    await fromApp({ type: 'nav', path: '/our-team/', canGoBack: true, canGoForward: false })
    expect((wrapper.find('.lp-address-input').element as HTMLInputElement).value).toBe('Our team')
    await fromApp({ type: 'nav', path: '/faq', canGoBack: true, canGoForward: false })
    expect((wrapper.find('.lp-address-input').element as HTMLInputElement).value).toBe('FAQ')
  })

  it('ignores messages from other origins and windows', async () => {
    await fromApp({ type: 'nav', path: '/evil', canGoBack: false, canGoForward: false }, 'https://evil.example')
    await fromApp({ type: 'nav', path: '/evil', canGoBack: false, canGoForward: false }, ORIGIN, window)
    expect((wrapper.find('.lp-address-input').element as HTMLInputElement).value).toBe('Home')
  })

  it('sends a typed address to the app, only to its origin', async () => {
    const post = vi.spyOn(frameWindow(), 'postMessage')
    const input = wrapper.find('.lp-address-input')
    await input.trigger('focus')
    await input.setValue('contact')
    await input.trigger('keydown', { key: 'Enter' })
    expect(post).toHaveBeenCalledWith({ target: 'imagi-preview', cmd: 'navigate', path: '/contact' }, ORIGIN)
  })

  it('sends an error the app logs straight on, with no Fix it button', async () => {
    status.mockResolvedValue({
      running: true, backend: { state: 'ready' }, frontend: { state: 'ready' },
      error_routing: { to: 'coordinator', conversation_id: 5, new: true },
    })
    await fromApp({ type: 'console', level: 'error', text: 'TypeError: boom', ts: Date.now() })
    await new Promise((r) => setTimeout(r, 350))
    await flushPromises()
    // The error went out with the next status poll, nobody pressing anything.
    const sent = status.mock.calls.map((call) => call[1]).flat()
    expect(sent.some((e: { text: string }) => e?.text === 'TypeError: boom')).toBe(true)
    expect(wrapper.emitted('errors-routed')?.[0]?.[0]).toEqual({ to: 'coordinator', conversation_id: 5, new: true })
    const banner = wrapper.find('[role=alert]')
    expect(banner.text()).toContain('TypeError: boom')
    expect(banner.text()).toContain('Sent to the coordinator')
    expect(banner.text()).not.toContain('Fix it')
  })

  it("doesn't treat a dropped live-reload socket as the app breaking", async () => {
    await fromApp({ type: 'console', level: 'error', text: '[vite] failed to connect to websocket.', ts: Date.now() })
    expect(wrapper.find('[role=alert]').exists()).toBe(false)
  })

  it('keeps the app behind a building notice until the home page lands, then loads it fresh', async () => {
    await wrapper.setProps({ building: true })
    await settle()
    const veil = wrapper.find('[data-testid=building-veil]')
    expect(veil.exists()).toBe(true)
    expect(veil.text()).toContain('Building your home page')
    // The servers came up underneath meanwhile.
    expect(veil.findAll('.lp-stage-row')[1]!.classes()).toContain('is-done')

    const before = wrapper.find('iframe').element
    await wrapper.setProps({ building: false })
    await settle()
    // A fresh frame for the finished page; the notice stays until it loads.
    expect(wrapper.find('iframe').element).not.toBe(before)
    expect(wrapper.find('[data-testid=building-veil]').exists()).toBe(true)
    await fromApp({ type: 'ready', path: '/', title: 'Demo' })
    expect(wrapper.find('[data-testid=building-veil]').exists()).toBe(false)
  })

  it('opens as soon as the home page is hot-swapped in, without reloading the frame', async () => {
    await wrapper.setProps({ building: true })
    await settle()
    const before = wrapper.find('iframe').element
    // Another file changing doesn't open it.
    await fromApp({ type: 'hmr', files: ['/src/apps/home/site-pages.ts'] })
    expect(wrapper.find('[data-testid=building-veil]').exists()).toBe(true)
    await fromApp({ type: 'hmr', files: ['/src/apps/home/views/HomeView.vue'] })
    expect(wrapper.find('[data-testid=building-veil]').exists()).toBe(false)
    // The build's status catching up leaves the open app alone.
    await wrapper.setProps({ building: false })
    await settle()
    expect(wrapper.find('iframe').element).toBe(before)
    expect(wrapper.find('[data-testid=building-veil]').exists()).toBe(false)
  })

  it('opens when a React home page is hot-swapped in', async () => {
    await wrapper.setProps({ building: true })
    await settle()
    await fromApp({ type: 'hmr', files: ['/src/apps/home/views/HomeView.tsx?t=1'] })
    expect(wrapper.find('[data-testid=building-veil]').exists()).toBe(false)
  })

  it("doesn't let a status poll sent before the app started stop it", async () => {
    wrapper.unmount()
    let started!: (s: typeof SESSION) => void
    let answered!: (s: Record<string, unknown>) => void
    start.mockReturnValue(new Promise((r) => { started = r }))
    status.mockReturnValue(new Promise((r) => { answered = r }))
    wrapper = mount(LivePreview, { props: { projectId: '7', building: true }, attachTo: document.body })
    // The start-progress poll goes out while the servers are still coming up.
    await new Promise((r) => setTimeout(r, 350))
    await flushPromises()
    expect(status).toHaveBeenCalled()
    started(SESSION)
    await settle()
    answered({ running: false })
    await settle()
    expect(wrapper.find('iframe').exists()).toBe(true)
    await wrapper.setProps({ building: false })
    await settle()
    await fromApp({ type: 'ready', path: '/', title: 'Demo' })
    expect(wrapper.find('[data-testid=building-veil]').exists()).toBe(false)
  })

  it('keeps the building notice up when the home page lands before the app has started', async () => {
    wrapper.unmount()
    let started!: (s: typeof SESSION) => void
    start.mockReturnValue(new Promise((r) => { started = r }))
    wrapper = mount(LivePreview, { props: { projectId: '7', building: true }, attachTo: document.body })
    await settle()
    await wrapper.setProps({ building: false })
    await settle()
    const veil = wrapper.find('[data-testid=building-veil]')
    expect(veil.exists()).toBe(true)
    expect(veil.findAll('.lp-stage-row')[0]!.classes()).toContain('is-done')

    started(SESSION)
    await settle()
    await fromApp({ type: 'ready', path: '/', title: 'Demo' })
    expect(wrapper.find('[data-testid=building-veil]').exists()).toBe(false)
  })

  it('follows an agent using the app in its own browser, and says who', async () => {
    // A status poll on demand: the page coming back into view asks for one.
    const poll = async () => {
      document.dispatchEvent(new Event('visibilitychange'))
      await settle()
    }
    const post = vi.spyOn(frameWindow(), 'postMessage')
    const ready = { running: true, backend: { state: 'ready' }, frontend: { state: 'ready' } }
    status.mockResolvedValue({ ...ready, agent: { path: '/book', action: 'left_click', label: 'Coordinator', at: 1 } })
    await poll()
    expect(post).toHaveBeenCalledWith({ target: 'imagi-preview', cmd: 'navigate', path: '/book' }, ORIGIN)
    expect(wrapper.find('[data-testid=agent-note]').text()).toBe('Coordinator is clicking')

    // The same action again doesn't pull the person back if they moved on.
    post.mockClear()
    await fromApp({ type: 'nav', path: '/faq', title: 'FAQ', canGoBack: true, canGoForward: false })
    await poll()
    expect(post).not.toHaveBeenCalledWith(expect.objectContaining({ cmd: 'navigate' }), ORIGIN)

    status.mockResolvedValue({ ...ready, agent: null })
    await poll()
    expect(wrapper.find('[data-testid=agent-note]').exists()).toBe(false)
  })

  it('says in plain words what the app is doing, and what each server is for', async () => {
    const badge = wrapper.find('[data-testid=server-status]')
    expect(badge.text()).toBe('App running')
    expect(badge.find('.iw-status--ok').exists()).toBe(true)

    await badge.trigger('click')
    const panel = wrapper.find('[role=dialog]')
    expect(panel.text()).toContain('Your app is running in this preview')
    expect(wrapper.find('[data-testid=server-row-frontend]').text()).toContain('Shows your pages')
    expect(wrapper.find('[data-testid=server-row-backend]').text()).toContain('Saves and serves your data')
    expect(wrapper.find('[data-testid=server-row-backend]').text()).toContain('Running')
  })

  it('opens the terminal from the servers menu, not the toolbar', async () => {
    const toolbar = wrapper.find('[role=toolbar]')
    expect(toolbar.find('button[aria-label="Console, network and server logs"]').exists()).toBe(false)
    expect(wrapper.findComponent({ name: 'PreviewDrawer' }).exists()).toBe(false)

    await wrapper.find('[data-testid=server-status]').trigger('click')
    const open = wrapper.find('[data-testid=open-terminal]')
    expect(open.text()).toContain('Open terminal')
    await open.trigger('click')

    expect(wrapper.findComponent({ name: 'PreviewDrawer' }).exists()).toBe(true)
    expect(wrapper.find('[role=dialog]').exists()).toBe(false)
  })

  it('tells the user when part of the app stops or is picking up a change', async () => {
    status.mockResolvedValue({ running: true, backend: { state: 'crashed' }, frontend: { state: 'ready' } })
    await new Promise((r) => setTimeout(r, 2100))
    await flushPromises()
    const badge = wrapper.find('[data-testid=server-status]')
    expect(badge.text()).toBe('App stopped')
    expect(badge.find('.iw-status--bad').exists()).toBe(true)

    status.mockResolvedValue({ running: true, backend: { state: 'ready' }, frontend: { state: 'reloading' } })
    await new Promise((r) => setTimeout(r, 2100))
    await flushPromises()
    expect(wrapper.find('[data-testid=server-status]').text()).toBe('Updating your app')
  })

  it('turns a picked element into context for the agent', async () => {
    await fromApp({
      type: 'picked', path: '/about',
      element: { tag: 'h1', id: '', classes: '', text: 'About', component: 'AboutView', chain: ['AboutView'], file: 'src/AboutView.vue' },
    })
    const text = wrapper.emitted('pick-element')?.[0]?.[0] as string
    expect(text).toBe('About the "About" heading on the /about page (src/AboutView.vue): ')
  })

  it('names the home page and the kind of element in plain words', async () => {
    await fromApp({
      type: 'picked', path: '/',
      element: { tag: 'a', id: '', classes: '', text: 'Book your appointment →', component: 'HomeView', chain: ['RouterLink', 'HomeView'], file: '' },
    })
    expect(wrapper.emitted('pick-element')?.[0]?.[0]).toBe('About the "Book your appointment →" link on the home page (HomeView): ')
  })

  it('sends nothing when the pick is cancelled', async () => {
    await wrapper.find('button[aria-label="Pick an element"]').trigger('click')
    expect(wrapper.find('button[aria-label="Pick an element"]').attributes('aria-pressed')).toBe('true')
    await fromApp({ type: 'picked', element: null })
    expect(wrapper.emitted('pick-element')).toBeUndefined()
    expect(wrapper.find('button[aria-label="Pick an element"]').attributes('aria-pressed')).toBe('false')
  })

  it('stops picking when the app reloads', async () => {
    await wrapper.find('button[aria-label="Pick an element"]').trigger('click')
    await wrapper.find('iframe').trigger('load')
    expect(wrapper.find('button[aria-label="Pick an element"]').attributes('aria-pressed')).toBe('false')
  })
})
