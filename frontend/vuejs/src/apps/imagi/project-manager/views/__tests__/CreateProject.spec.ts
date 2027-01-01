import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises, RouterLinkStub } from '@vue/test-utils'
import { nextTick, reactive, ref } from 'vue'

const push = vi.fn()
vi.mock('vue-router', () => ({
  useRouter: () => ({ push, currentRoute: ref({ name: 'project-create', params: {} }) }),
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
vi.mock('@/apps/home/utils/pendingIdea', () => ({ takePendingIdea: () => { const v = pendingIdea.value; pendingIdea.value = ''; return v } }))
// Which AI accounts are connected: null until the server says, then a list.
const aiAccounts = reactive({
  connected: null as null | string[],
  fetchConnected: vi.fn().mockResolvedValue(undefined),
})
vi.mock('@/apps/imagi/build/stores/aiAccountsStore', () => ({ useAIAccountsStore: () => aiAccounts }))

import CreateProject from '../CreateProject.vue'

const mountPage = (options: { attachTo?: HTMLElement } = {}) =>
  mount(CreateProject, {
    ...options,
    global: {
      stubs: {
        DefaultLayout: { template: '<div class="layout"><slot /></div>' },
        ConfirmModal: true,
        RouterLink: RouterLinkStub,
      },
    },
  })

const DESCRIPTION = 'Neighbourhood sourdough bakery taking weekend pre-orders.'
const ACTIONS = 'Order bread for Saturday.'
const answerBasics = async (wrapper: ReturnType<typeof mountPage>) => {
  await wrapper.find('#project-idea').setValue(DESCRIPTION)
  await wrapper.find('#project-actions').setValue(ACTIONS)
}
const pick = (wrapper: ReturnType<typeof mountPage>, question: string, answer: string) =>
  wrapper.findAll(`[aria-labelledby="run-${question}"] [role="radio"]`)
    .find((b) => b.text() === answer)!.trigger('click')

/**
 * The create page ("Studio") is the app's name on top, then three numbered
 * steps (what is it, how should it run, how does it look) beside a pinned
 * preview of the app. What matters is that the steps
 * follow what is typed, and that the Create app button under the preview
 * still sends the same fields under the same rules as before.
 */
describe('CreateProject (Brief)', () => {
  beforeEach(() => {
    store.projects = []
    store.createProject.mockReset()
    push.mockReset()
    usage.plan = null
  })

  it('starts on the first step with nothing done and no errors yet', async () => {
    const wrapper = mountPage()
    await flushPromises()
    const steps = wrapper.findAll('.step')
    expect(steps).toHaveLength(4)
    expect(steps[0].classes()).toContain('is-current')
    expect(wrapper.findAll('.step.is-done')).toHaveLength(0)
    // The button stays pressable so it can say what is missing.
    expect(wrapper.find('.create-submit').attributes('disabled')).toBeUndefined()
    expect(wrapper.find('.field-error').exists()).toBe(false)
    expect(wrapper.find('.create-errors').exists()).toBe(false)
  })

  it('asks for the name as step 1, in a plain labelled field', async () => {
    const wrapper = mountPage()
    await flushPromises()
    const name = wrapper.find('#project-name')
    expect(wrapper.find('label[for="project-name"]').text()).toBe('What\u2019s your app called?')
    expect(name.element.closest('.step')).toBe(wrapper.findAll('.step')[0].element)
    expect(name.attributes('aria-describedby')).toBe('project-name-hint')
    expect(wrapper.findAll('.step__node').map((n) => n.text())).toEqual(['01', '02', '03', '04'])
  })

  it('is a Frame page: an ink Create app pill in the studio panel, and no lit rail', async () => {
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.classes()).toEqual(expect.arrayContaining(['frame', 'projects-page']))
    // The panel sits on the painted frame, like the homepage's screenshots.
    expect(wrapper.find('.studio__side > .fm-art > .pm-studio').classes()).toContain('pm-panel')
    expect(wrapper.find('.create-submit').classes()).toContain('btn')
    expect(wrapper.html()).not.toContain('sl-grad')
    expect(wrapper.html()).not.toContain('sl-amber')
    expect(wrapper.find('.sl-spot').exists()).toBe(false)
  })

  it('asks about the app, with one Create app button and no summary card', async () => {
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('Create an app')
    // Two or three short questions in each section, never more.
    const basics = wrapper.findAll('.step')[1]
    expect(basics.text()).toContain('What is your app?')
    expect(basics.findAll('label').map((l) => l.text().replace(/\s+/g, ' '))).toEqual([
      'What is it, and who is it for?', 'What can people do in it?', 'What does it keep track of? Optional',
    ])
    expect(wrapper.findAll('.step')[2].findAll('[role="radiogroup"]')).toHaveLength(3)
    expect(wrapper.findAll('.step')[2].find('textarea').exists()).toBe(false)
    expect(wrapper.findAll('.step')[2].text()).toContain('How should it run?')
    expect(wrapper.findAll('.step')[2].text()).toContain('Optional')
    expect(wrapper.find('.create-submit').text()).toBe('Create app')
    expect(wrapper.text()).not.toContain('What the agent receives')
  })

  it('moves along the rail as the answers come in', async () => {
    const wrapper = mountPage()
    await wrapper.find('#project-name').setValue('Little Loaf')
    expect(wrapper.find('.app-name').classes()).toContain('is-filled')
    expect(wrapper.findAll('.step')[0].classes()).toContain('is-done')
    expect(wrapper.findAll('.step')[1].classes()).toContain('is-current')

    await wrapper.find('#project-idea').setValue(DESCRIPTION)
    expect(wrapper.findAll('.step')[1].classes()).not.toContain('is-done')
    await wrapper.find('#project-actions').setValue(ACTIONS)
    expect(wrapper.findAll('.step')[1].classes()).toContain('is-done')
    expect(wrapper.findAll('.step')[2].classes()).toContain('is-current')

    await pick(wrapper, 'people', 'Hundreds')
    expect(wrapper.findAll('.step')[2].classes()).toContain('is-done')
    // Back to not knowing leaves the step open again.
    await pick(wrapper, 'people', 'Not sure')
    expect(wrapper.findAll('.step')[2].classes()).not.toContain('is-done')
  })

  it('checks a typed step once the person is done typing in it', async () => {
    const wrapper = mountPage({ attachTo: document.body })
    const step = (n: number) => wrapper.findAll('.step')[n - 1].classes()
    const focusOn = async (w: { element: Element }, how: 'focus' | 'blur') => {
      ;(w.element as HTMLElement)[how]()
      await nextTick()
    }
    const name = wrapper.find('#project-name')
    await focusOn(name, 'focus')
    await name.setValue('L')
    expect(step(1)).not.toContain('is-done')
    await focusOn(name, 'blur')
    expect(step(1)).toContain('is-done')

    await wrapper.find('#project-idea').setValue(DESCRIPTION)
    const actions = wrapper.find('#project-actions')
    await focusOn(actions, 'focus')
    await actions.setValue('Order')
    expect(step(2)).not.toContain('is-done')
    await focusOn(actions, 'blur')
    expect(step(2)).toContain('is-done')

    // A tap isn't typing, so it checks at once, with the focus still there.
    const hundreds = wrapper.findAll('[role="radio"]').find((b) => b.text() === 'Hundreds')!
    await focusOn(hundreds, 'focus')
    await hundreds.trigger('click')
    expect(step(3)).toContain('is-done')
    wrapper.unmount()
  })

  it('sends every answer, trimmed, and opens the new project', async () => {
    store.createProject.mockResolvedValue({ id: 9, name: 'Little Loaf' })
    const wrapper = mountPage()
    await wrapper.find('#project-name').setValue('  Little Loaf ')
    await answerBasics(wrapper)
    await wrapper.find('#project-records').setValue(' Loaves and orders ')
    await pick(wrapper, 'people', 'Hundreds')
    await pick(wrapper, 'busy', 'In sudden rushes')
    await wrapper.find('.note-btn').trigger('click')
    await wrapper.find('#project-design').setValue('Warm and minimal')
    // The button sits inside the form, under the pinned preview.
    expect(wrapper.find('form#create-project .studio__side button[type="submit"].create-submit').exists()).toBe(true)
    await wrapper.find('form#create-project').trigger('submit')
    await flushPromises()
    expect(store.createProject).toHaveBeenCalledWith({
      name: 'Little Loaf',
      description: `${DESCRIPTION}\n\nWhat people can do:\n${ACTIONS}\n\nWhat it keeps track of:\nLoaves and orders`,
      app_details: 'People using it: hundreds.\nBusy times: sudden rushes, with many people at once.',
      design_preferences: 'Warm and minimal',
    })
    expect(push).toHaveBeenCalledWith({ name: 'builder-workspace', params: { projectName: 'little-loaf' } })
  })

  it('creates without an answer to how it should run, and sends none', async () => {
    store.createProject.mockResolvedValue({ id: 9, name: 'Little Loaf' })
    const wrapper = mountPage()
    await wrapper.find('#project-name').setValue('Little Loaf')
    await answerBasics(wrapper)
    await wrapper.find('form#create-project').trigger('submit')
    await flushPromises()
    expect(store.createProject.mock.calls[0][0].app_details).toBe('')
  })

  it('answers how it should run from the keyboard', async () => {
    const wrapper = mountPage({ attachTo: document.body })
    const radios = () => wrapper.findAll('[aria-labelledby="run-people"] [role="radio"]')
    expect(radios().map((r) => r.attributes('tabindex'))).toEqual(['0', '-1', '-1', '-1'])
    await radios()[0].trigger('keydown', { key: 'ArrowRight' })
    expect(radios()[1].attributes('aria-checked')).toBe('true')
    expect(document.activeElement).toBe(radios()[1].element)
    await radios()[1].trigger('keydown', { key: 'ArrowLeft' })
    expect(radios()[0].attributes('aria-checked')).toBe('true')
    wrapper.unmount()
  })

  it('says what is missing beside each field when Create app is pressed too early', async () => {
    const wrapper = mountPage({ attachTo: document.body })
    await wrapper.find('form#create-project').trigger('submit')
    await flushPromises()
    expect(store.createProject).not.toHaveBeenCalled()
    expect(wrapper.find('#project-name-error').text()).toBe('Give your app a name.')
    expect(wrapper.find('#project-idea-error').text()).toBe('Say what your app is and who it\u2019s for.')
    expect(wrapper.find('#project-actions-error').text()).toBe('Say what people can do in your app.')
    expect(wrapper.find('#project-name').attributes('aria-invalid')).toBe('true')
    expect(wrapper.find('#project-name').attributes('aria-describedby')).toContain('project-name-error')
    // Under the button, the list of what to fix, and focus on the first.
    expect(wrapper.find('.create-errors').attributes('role')).toBe('alert')
    expect(wrapper.findAll('.create-errors__link').map((b) => b.text()))
      .toEqual(['App name', 'What is it, and who is it for?', 'What can people do in it?'])
    expect(document.activeElement?.id).toBe('project-name')
    await wrapper.findAll('.create-errors__link')[2].trigger('click')
    expect(document.activeElement?.id).toBe('project-actions')
    wrapper.unmount()
  })

  it('clears each message as its field is fixed, and says how much more the idea needs', async () => {
    const wrapper = mountPage()
    await wrapper.find('form#create-project').trigger('submit')
    await wrapper.find('#project-name').setValue('Little Loaf')
    expect(wrapper.find('#project-name-error').exists()).toBe(false)
    // Only the idea has a length to reach; a word will do for the rest.
    await wrapper.find('#project-idea').setValue('Sourdough bakery')
    expect(wrapper.find('#project-idea-meter').text()).toBe('4 more characters')
    expect(wrapper.find('#project-idea-error').text()).toBe('Say a little more about your app: 4 more characters.')
    await wrapper.find('#project-actions').setValue('Order')
    expect(wrapper.find('#project-actions-error').exists()).toBe(false)
    await answerBasics(wrapper)
    expect(wrapper.find('.field-error').exists()).toBe(false)
    expect(wrapper.find('.create-errors').exists()).toBe(false)
  })

  it('shows a field the server refused beside that field, until it is edited', async () => {
    store.createProject.mockRejectedValue(Object.assign(new Error('A project with this name already exists.'), {
      fieldErrors: { name: 'A project with this name already exists.' },
    }))
    const wrapper = mountPage()
    await wrapper.find('#project-name').setValue('Little Loaf')
    await answerBasics(wrapper)
    await wrapper.find('form#create-project').trigger('submit')
    await flushPromises()
    expect(wrapper.find('#project-name-error').text()).toBe('A project with this name already exists.')
    expect(wrapper.findAll('.create-errors__link').map((b) => b.text())).toEqual(['App name'])
    expect(store.clearError).toHaveBeenCalled()
    await wrapper.find('#project-name').setValue('Little Loaf Two')
    expect(wrapper.find('#project-name-error').exists()).toBe(false)
  })

  it('pins one large preview beside the steps that follows the name, words and picks', async () => {
    const wrapper = mountPage()
    const pinned = () => wrapper.find('.studio__preview')
    // Shown from the start (a neutral app until a look is picked), and only
    // once: How does it look leaves its own large preview out.
    expect(pinned().find('.pv-title').text()).toBe('Your app')
    expect(pinned().text()).toContain('Imagi picks the look if you skip it')
    expect(wrapper.find('.design .preview').exists()).toBe(false)

    await wrapper.find('#project-name').setValue('Little Loaf')
    await wrapper.find('#project-idea').setValue('A pre-order site for my bakery. Customers pick loaves for Saturday.')
    expect(pinned().find('.pv-title').text()).toBe('Little Loaf')
    expect(pinned().find('.pv-text').text()).toBe('A pre-order site for my bakery.')

    await wrapper.find('#design-style').setValue('friendly')
    expect(pinned().find('.pv').attributes('data-style')).toBe('friendly')
    expect(pinned().text()).not.toContain('Imagi picks the look if you skip it')
  })

  it('builds a starter design from a style, a colour scheme and a note', async () => {
    store.createProject.mockResolvedValue({ id: 9, name: 'Little Loaf' })
    const wrapper = mountPage()
    const style = () => wrapper.find('#design-style').element as HTMLSelectElement
    const colour = () => wrapper.find('#design-colour').element as HTMLSelectElement
    await wrapper.find('#design-style').setValue('friendly')
    await wrapper.find('#design-colour').setValue('ocean')
    await wrapper.find('.note-btn').trigger('click')
    await wrapper.find('#project-design').setValue('Use our green logo')
    expect(style().value).toBe('friendly')
    expect(colour().value).toBe('ocean')
    expect(wrapper.findAll('.step')[3].classes()).toContain('is-done')
    expect(wrapper.find('.studio__preview .pv').attributes('data-style')).toBe('friendly')

    // A change of mind swaps the colours.
    await wrapper.find('#design-colour').setValue('forest')
    expect(colour().value).toBe('forest')

    await wrapper.find('#project-name').setValue('Little Loaf')
    await answerBasics(wrapper)
    await wrapper.find('form#create-project').trigger('submit')
    await flushPromises()
    expect(store.createProject.mock.calls[0][0].design_preferences).toBe([
      'Style: Friendly (soft rounded corners, pill buttons, gentle shadows, centred welcoming headings).',
      'Fonts: a rounded sans-serif (such as Nunito or Quicksand).',
      'Colours: Forest scheme, primary #1F5A40, accent #8DBF96, background #F4F1E8, text #1B2A22.',
      'Theme: light mode.',
      'Also: Use our green logo',
    ].join('\n'))
  })

  it('clears the look when Imagi is left to choose', async () => {
    const wrapper = mountPage()
    await wrapper.find('#design-style').setValue('professional')
    expect(wrapper.findAll('.step')[3].classes()).toContain('is-done')
    await wrapper.find('.step__link').trigger('click')
    expect((wrapper.find('#design-style').element as HTMLSelectElement).value).toBe('')
    expect(wrapper.findAll('.step')[3].classes()).not.toContain('is-done')
    expect(wrapper.find('.studio__preview').text()).toContain('Imagi picks the look if you skip it')
  })

  it('sits under Projects, with the way back, and asks how the app looks', async () => {
    const wrapper = mountPage()
    await flushPromises()
    const back = wrapper.findAllComponents(RouterLinkStub).find((l) => l.attributes('id') === 'create-back')
    expect(back?.props('to')).toEqual({ name: 'projects' })
    expect(wrapper.find('[aria-current="page"]').text()).toBe('New app')
    expect(wrapper.findAll('.step')[3].text()).toContain('How does it look?')
    // The list of projects lives on Projects, not here.
    expect(wrapper.find('.project-list').exists()).toBe(false)
  })

  it('fills in an idea typed on the home page', async () => {
    pendingIdea.value = 'A booking site for my barbershop, for regulars and walk-ins.'
    const wrapper = mountPage()
    await flushPromises()
    expect((wrapper.find('#project-idea').element as HTMLTextAreaElement).value)
      .toBe('A booking site for my barbershop, for regulars and walk-ins.')
    expect((wrapper.find('#project-name').element as HTMLInputElement).value).toBe('')
  })

  it('sorts a longer idea into the name, what it is and what people can do', async () => {
    pendingIdea.value = 'A booking site called Sharp Cuts for my barbershop. Regulars pick a barber and a time. I see the day at a glance.'
    const wrapper = mountPage()
    await flushPromises()
    expect((wrapper.find('#project-name').element as HTMLInputElement).value).toBe('Sharp Cuts')
    expect((wrapper.find('#project-idea').element as HTMLTextAreaElement).value)
      .toBe('A booking site called Sharp Cuts for my barbershop.')
    expect((wrapper.find('#project-actions').element as HTMLTextAreaElement).value)
      .toBe('Regulars pick a barber and a time. I see the day at a glance.')
    expect(wrapper.findAll('.step.is-done')).toHaveLength(2)
  })

  it('swaps the create for a limit note once a limited plan is full', async () => {
    usage.plan = { id: 'free', name: 'Free', maxActiveProjects: 1 }
    store.projects = [{ id: 1, name: 'Little Loaf', updated_at: '2026-10-01T00:00:00Z' }]
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.find('button.create-submit').exists()).toBe(false)
    expect(wrapper.text()).not.toContain('See plans')
    expect(wrapper.find('.create-note--limit').text()).toBe(
      "You're at your plan's project limit. Delete a project to make room for a new one.",
    )
  })

  it('lets Free create any number of projects', async () => {
    usage.plan = { id: 'free', name: 'Free', maxActiveProjects: null }
    store.projects = [1, 2, 3].map((id) => ({ id, name: `App ${id}`, updated_at: '2026-10-01T00:00:00Z' }))
    const wrapper = mountPage()
    await flushPromises()
    expect(wrapper.find('button.create-submit').exists()).toBe(true)
    expect(wrapper.find('.create-note--limit').exists()).toBe(false)
  })
})

/**
 * Step 2 of 3. Someone who skipped Connect your AI can still look around, but
 * the page reminds them that building needs a connected account.
 */
describe('CreateProject (Connect your AI reminder)', () => {
  beforeEach(() => {
    store.projects = []
    usage.plan = null
    aiAccounts.connected = null
    aiAccounts.fetchConnected.mockClear()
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
