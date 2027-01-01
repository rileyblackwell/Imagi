import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises, RouterLinkStub } from '@vue/test-utils'
import { reactive, ref } from 'vue'

const push = vi.fn()
const replace = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({ push, replace, currentRoute: ref({ name: 'projects', params: {} }) }),
}))

const store = reactive({
  projects: [] as any[],
  loading: false,
  error: null as string | null,
  isAuthenticated: true,
  setAuthenticated: vi.fn(),
  fetchProjects: vi.fn().mockResolvedValue(undefined),
  createProject: vi.fn(),
  deleteProject: vi.fn(),
  clearError: vi.fn(),
})
vi.mock('@/apps/imagi/build/stores/projectStore', () => ({ useProjectStore: () => store }))
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => ({ isAuthenticated: true }) }))
vi.mock('@/shared/composables/useNotification', () => ({ useNotification: () => ({ showNotification: vi.fn() }) }))
vi.mock('@/shared/stores/notificationStore', () => ({ useNotificationStore: () => ({ clear: vi.fn() }) }))
vi.mock('@/apps/imagi/build/composables/useConfirm', () => ({
  useConfirm: () => ({
    confirm: vi.fn(),
    isModalOpen: ref(false),
    modalOptions: ref({}),
    handleConfirm: vi.fn(),
    handleCancel: vi.fn(),
  }),
}))
// The plan as the usage endpoint reports it; null until loaded. The limit
// check mirrors the real store's canCreateProject.
const usage = reactive({
  plan: null as null | { id: string; name: string; maxActiveProjects: number | null },
  fetchUsage: vi.fn().mockResolvedValue(undefined),
  canCreateProject(active: number) {
    const limit = usage.plan?.maxActiveProjects ?? null
    return limit === null || active < limit
  },
})
vi.mock('@/shared/stores/usage', () => ({ useUsageStore: () => usage }))
const pendingIdea = { value: '' }
vi.mock('@/apps/home/utils/pendingIdea', () => ({ peekPendingIdea: () => pendingIdea.value }))
// Which AI accounts are connected: null until the server says, then a list.
const aiAccounts = reactive({
  connected: null as null | string[],
  fetchConnected: vi.fn().mockResolvedValue(undefined),
})
vi.mock('@/apps/imagi/build/stores/aiAccountsStore', () => ({ useAIAccountsStore: () => aiAccounts }))

vi.mock('@/apps/imagi/build/services/projectService', () => ({
  ProjectService: { getProjectPicture: vi.fn().mockResolvedValue({ image: null, version: '', updating: false }) },
}))

import Projects from '../Projects.vue'

const mountPage = (options: { attachTo?: HTMLElement } = {}) =>
  mount(Projects, {
    ...options,
    global: {
      stubs: {
        DefaultLayout: { template: '<div class="layout"><slot /></div>' },
        ConfirmModal: true,
        RouterLink: RouterLinkStub,
      },
    },
  })

const link = (wrapper: ReturnType<typeof mountPage>, id: string) =>
  wrapper.findAllComponents(RouterLinkStub).find((l) => l.attributes('id') === id)

/** n apps, the last made edited last */
const apps = (n: number) => Array.from({ length: n }, (_, i) => ({
  id: i + 1, name: `App ${i + 1}`, updated_at: new Date(Date.UTC(2026, 8, i + 1)).toISOString(),
}))

/**
 * The projects page lists the apps you have and sends you to the create page
 * to start a new one. Creating an app has its own page (CreateProject.vue).
 */
describe('Projects (list)', () => {
  beforeEach(() => {
    store.projects = []
    push.mockReset()
    replace.mockReset()
    usage.plan = null
    pendingIdea.value = ''
  })

  it('is a Frame page headed Projects, with a Create new app button and no create form', async () => {
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.classes()).toEqual(expect.arrayContaining(['frame', 'projects-page']))
    expect(wrapper.find('h1').text()).toBe('Projects')
    const create = link(wrapper, 'create-new-app')
    expect(create?.text()).toBe('Create new app')
    expect(create?.props('to')).toEqual({ name: 'project-create' })
    expect(create?.classes()).toContain('btn')
    expect(wrapper.find('form#create-project').exists()).toBe(false)
    expect(wrapper.find('#project-name').exists()).toBe(false)
  })

  it('puts Create new app first, with no card behind it, then "or", then the apps there are', async () => {
    store.projects = apps(2)
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.find('.pm-create').text()).toBe('Create new app')
    expect(wrapper.find('#create-new-app').element.closest('.pm-panel, .lit-box')).toBeNull()
    expect(wrapper.find('.pm-count').text()).toContain('2 apps')
    const html = wrapper.html()
    const order = ['id="create-new-app"', 'pm-or', 'id="project-search"', 'project-list'].map((part) => html.indexOf(part))
    expect(order).toEqual([...order].sort((a, b) => a - b))
    expect(order[0]).toBeGreaterThan(-1)
  })

  it('says where the first app will show up when there are none', async () => {
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.text()).toContain('No apps yet.')
    expect(link(wrapper, 'create-new-app')).toBeDefined()
    expect(wrapper.find('#project-search').exists()).toBe(false)
  })

  it('shows the five edited last, and six more each time', async () => {
    store.projects = apps(13)
    const wrapper = mountPage({ attachTo: document.body })
    await flushPromises()
    const names = () => wrapper.findAll('.row__name').map((n) => n.text())
    expect(names()).toEqual(['App 13', 'App 12', 'App 11', 'App 10', 'App 9'])
    expect(wrapper.find('.pm-count').text()).toContain('13 apps')
    expect(wrapper.find('.pm-more').text()).toContain('8 more apps')

    await wrapper.find('#load-more').trigger('click')
    await flushPromises()
    expect(names()).toHaveLength(11)
    // The first new one has the focus, so the keyboard carries on from there
    expect(document.activeElement?.textContent).toContain('App 8')
    expect(wrapper.find('.pm-more').text()).toContain('2 more apps')

    await wrapper.find('#load-more').trigger('click')
    expect(names()).toHaveLength(13)
    expect(wrapper.find('.pm-more').exists()).toBe(false)
    wrapper.unmount()
  })

  it('searches every app, anywhere in its name', async () => {
    store.projects = [...apps(13), { id: 99, name: 'Corner Bakery Orders', updated_at: '2020-01-01T00:00:00Z' }]
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.text()).not.toContain('Corner Bakery Orders')
    await wrapper.find('#project-search').setValue('bakery')
    expect(wrapper.findAll('.row__name').map((n) => n.text())).toEqual(['Corner Bakery Orders'])
    expect(wrapper.find('.pm-count').text()).toContain('1 found')
    await wrapper.find('#project-search').setValue('zzz')
    expect(wrapper.text()).toContain('No project matches')
  })

  it('gives each project its own lit card, most recently edited first', async () => {
    store.projects = [
      { id: 1, name: 'Older', updated_at: '2026-10-01T00:00:00Z' },
      { id: 2, name: 'Newer', updated_at: '2026-10-07T00:00:00Z' },
    ]
    const wrapper = mountPage()
    await flushPromises()
    const rows = wrapper.findAll('.project-list .row')
    expect(rows.map((r) => r.find('.row__name').text())).toEqual(['Newer', 'Older'])
    // One lit edge per app, none around the whole list, and no numbers
    expect(wrapper.findAll('.project-list > li.lit-box')).toHaveLength(2)
    expect(wrapper.find('.project-list').classes()).not.toContain('lit-box')
    // No 01/02 number tiles (a year such as 2026 is fine)
    expect(wrapper.find('.project-list').text()).not.toMatch(/0[12](?!\d)/)
  })

  it('swaps Create new app for a limit note once a limited plan is full', async () => {
    usage.plan = { id: 'free', name: 'Free', maxActiveProjects: 1 }
    store.projects = [{ id: 1, name: 'Little Loaf', updated_at: '2026-10-01T00:00:00Z' }]
    const wrapper = mountPage()
    await flushPromises()
    expect(link(wrapper, 'create-new-app')).toBeUndefined()
    expect(wrapper.find('.create-note--limit').text()).toBe(
      "You're at your plan's project limit. Delete a project to make room for a new one.",
    )
  })

  it('lets Free create any number of projects', async () => {
    usage.plan = { id: 'free', name: 'Free', maxActiveProjects: null }
    store.projects = [1, 2, 3].map((id) => ({ id, name: `App ${id}`, updated_at: '2026-10-01T00:00:00Z' }))
    const wrapper = mountPage()
    await flushPromises()
    expect(link(wrapper, 'create-new-app')).toBeDefined()
    expect(wrapper.find('.create-note--limit').exists()).toBe(false)
  })

  it('stays on the projects page when an idea from the home page is waiting', async () => {
    // The home page's prompt opens the create page itself; the projects page
    // never sends anyone on to it.
    pendingIdea.value = 'A booking site for my barbershop.'
    mountPage()
    await flushPromises()
    expect(replace).not.toHaveBeenCalledWith({ name: 'project-create' })
    expect(push).not.toHaveBeenCalledWith({ name: 'project-create' })
  })
})

/**
 * Step 2 of 3. Someone who skipped Connect your AI can still look around, but
 * the page reminds them that building needs a connected account.
 */
describe('Projects (Connect your AI reminder)', () => {
  beforeEach(() => {
    store.projects = []
    usage.plan = null
    aiAccounts.connected = null
    aiAccounts.fetchConnected.mockClear()
    pendingIdea.value = ''
  })

  it('asks the server which AI accounts are connected', async () => {
    mountPage()
    await flushPromises()
    expect(aiAccounts.fetchConnected).toHaveBeenCalled()
  })

  it('shows the reminder, with a link back to Connect your AI, when none is connected', async () => {
    aiAccounts.connected = []
    const wrapper = mountPage()
    await flushPromises()
    const note = wrapper.find('.ai-nudge')
    expect(note.exists()).toBe(true)
    expect(note.text()).toContain('Connect ChatGPT so Imagi')
    const link = wrapper.findAllComponents(RouterLinkStub).find((l) => l.attributes('id') === 'projects-connect-ai')
    expect(link?.props('to')).toEqual({ name: 'ai-setup' })
  })

  it('stays quiet while the answer is unknown', async () => {
    aiAccounts.connected = null
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.find('.ai-nudge').exists()).toBe(false)
  })

  it('stays quiet once an account is connected', async () => {
    aiAccounts.connected = ['chatgpt']
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.find('.ai-nudge').exists()).toBe(false)
  })
})
