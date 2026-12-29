import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import { mount, flushPromises, type VueWrapper } from '@vue/test-utils'
import { nextTick } from 'vue'
import { setActivePinia, createPinia } from 'pinia'
import WorkspaceSettings from '../organisms/workspace/WorkspaceSettings.vue'
import { useWorkspaceSettings } from '@/apps/imagi/build/composables/useWorkspaceSettings'
import { useAgentStore } from '@/apps/imagi/build/stores/agentStore'
import { useModelDefaultsStore } from '@/shared/stores/modelDefaults'

const api = vi.hoisted(() => ({
  get: vi.fn(),
  put: vi.fn(),
  post: vi.fn(),
  patch: vi.fn(),
  delete: vi.fn(),
}))
vi.mock('@/shared/services/api', () => ({ default: api }))

const SAVED = {
  coordinator: { model: 'claude-opus-5-6', effort: 'medium', service_tier: '' },
  thread: { model: 'claude-opus-5-6', effort: 'medium', service_tier: '' },
  saved: false,
}

const stubs = { 'router-link': { template: '<a><slot /></a>' } }

describe('WorkspaceSettings', () => {
  let wrapper: VueWrapper | null = null
  const panel = () => document.body.querySelector('[role="dialog"]')
  const group = (role: 'coordinator' | 'thread') =>
    document.body.querySelector<HTMLElement>(`.default-models__group[data-role="${role}"]`)!
  const radiogroups = (el: HTMLElement) => Array.from(el.querySelectorAll<HTMLElement>('[role="radiogroup"]'))
  const checked = (el: HTMLElement) =>
    el.querySelector('[aria-checked="true"] .choice-segments__name')?.textContent?.trim()
  const option = (el: HTMLElement, name: string) =>
    Array.from(el.querySelectorAll<HTMLButtonElement>('button')).find(b => b.textContent?.includes(name))!
  const saveButton = () => document.body.querySelector<HTMLButtonElement>('.default-models__save')!
  const tab = (name: string) =>
    Array.from(document.body.querySelectorAll<HTMLButtonElement>('[role="tab"]')).find(b => b.textContent?.includes(name))!

  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    useWorkspaceSettings().closeSettings()
    api.get.mockReset()
    api.put.mockReset()
    api.get.mockImplementation(async (url: string) => {
      if (url.includes('model-defaults')) return { data: SAVED }
      return { data: {} }
    })
  })
  afterEach(() => {
    wrapper?.unmount()
    wrapper = null
  })

  async function open() {
    wrapper = mount(WorkspaceSettings, { attachTo: document.body, global: { stubs } })
    useWorkspaceSettings().openSettings()
    await flushPromises()
  }

  it('stays shut until the gear opens it, and closes again', async () => {
    wrapper = mount(WorkspaceSettings, { attachTo: document.body, global: { stubs } })
    expect(panel()).toBeNull()
    useWorkspaceSettings().openSettings()
    await flushPromises()
    expect(panel()?.textContent).toContain('Workspace settings')
    ;(document.body.querySelector('[aria-label="Close settings"]') as HTMLButtonElement).click()
    await nextTick()
    expect(useWorkspaceSettings().open.value).toBe(false)
  })

  it("keeps the project's own checks, which every thread reads", async () => {
    useAgentStore().projectId = '7'
    api.get.mockResolvedValue({ data: { check_instructions: 'Prices in dollars' } })
    api.patch.mockResolvedValue({ data: { check_instructions: 'Prices in euros' } })
    await open()
    tab('Checks').click()
    await flushPromises()
    const box = document.body.querySelector<HTMLTextAreaElement>('#project-checks')!
    expect(box.value).toBe('Prices in dollars')
    box.value = 'Prices in euros '
    box.dispatchEvent(new Event('input'))
    document.body.querySelector('[data-testid="checks-form"]')!.dispatchEvent(new Event('submit'))
    await flushPromises()
    expect(api.patch).toHaveBeenCalledWith('/v1/project-manager/projects/7/', { check_instructions: 'Prices in euros' })
    expect(document.body.textContent).toContain('Threads use these from their next message.')
  })

  it('opens on Models: a coordinator and a threads default, Opus 5.6 on Medium', async () => {
    await open()
    expect(tab('Models').getAttribute('aria-selected')).toBe('true')
    for (const role of ['coordinator', 'thread'] as const) {
      const [family, model, effort] = radiogroups(group(role))
      expect(checked(family!)).toBe('Claude')
      expect(checked(model!)).toBe('Opus 5.6')
      expect(checked(effort!)).toBe('Medium')
    }
    expect(group('coordinator').textContent).toContain('Coordinator')
    expect(group('thread').textContent).toContain('Threads')
  })

  it('offers no switch-all-threads button, only "Set new default"', async () => {
    await open()
    expect(panel()?.textContent).not.toMatch(/Switch \d+ thread/)
    expect(saveButton().textContent?.trim()).toBe('Set new default')
    expect(saveButton().disabled).toBe(true)
    expect(panel()?.textContent).toContain('Ones already running keep their own')
  })

  it('saves both defaults with one button and changes no running thread', async () => {
    const agents = useAgentStore()
    agents.instances = [
      { id: 't1', kind: 'task', selectedModelId: 'claude-opus-5-6', selectedEffort: 'medium' } as any,
    ]
    api.put.mockImplementation(async (_url: string, body: any) => ({ data: { ...body, saved: true } }))
    await open()
    const [, coordModel] = radiogroups(group('coordinator'))
    option(coordModel!, 'Fable').click()
    const [, , threadEffort] = radiogroups(group('thread'))
    option(threadEffort!, 'High').click()
    await nextTick()
    expect(saveButton().disabled).toBe(false)
    saveButton().click()
    await flushPromises()
    expect(api.put).toHaveBeenCalledWith('/v1/agents/model-defaults/', {
      coordinator: { model: 'claude-fable-5-2', effort: 'medium', service_tier: '' },
      thread: { model: 'claude-opus-5-6', effort: 'high', service_tier: '' },
    })
    expect(panel()?.textContent).toContain('New defaults set.')
    expect(useModelDefaultsStore().saved).toBe(true)
    expect(agents.instances[0]).toMatchObject({ selectedModelId: 'claude-opus-5-6', selectedEffort: 'medium' })
  })

  it('shows Fast mode only for a model that offers it, like Luna', async () => {
    await open()
    expect(document.body.querySelector('[data-testid="fast-mode-thread"]')).toBeNull()
    const [family] = radiogroups(group('thread'))
    option(family!, 'ChatGPT').click()
    await nextTick()
    const [, model] = radiogroups(group('thread'))
    option(model!, 'Luna').click()
    await nextTick()
    const fast = document.body.querySelector<HTMLElement>('[data-testid="fast-mode-thread"]')!
    expect(fast.textContent).toContain('Fast mode')
    const toggle = fast.querySelector<HTMLButtonElement>('[role="switch"]')!
    expect(toggle.getAttribute('aria-checked')).toBe('false')
    toggle.click()
    await nextTick()
    expect(toggle.getAttribute('aria-checked')).toBe('true')
    // Back on Claude, Claude's model at the same tier is picked, and the
    // switch goes with no model to click first.
    option(radiogroups(group('thread'))[0]!, 'Claude').click()
    await nextTick()
    await nextTick()
    expect(checked(radiogroups(group('thread'))[1]!)).toBe('Haiku 5.5')
    expect(document.body.querySelector('[data-testid="fast-mode-thread"]')).toBeNull()
  })

  it('switching the AI account picks that account\'s model at the same tier', async () => {
    await open()
    option(radiogroups(group('coordinator'))[0]!, 'ChatGPT').click()
    await nextTick()
    await nextTick()
    expect(checked(radiogroups(group('coordinator'))[1]!)).toBe('Sol')
    expect(saveButton().disabled).toBe(false)
  })

  it('has Checks, AI accounts, Usage and Account tabs, with arrow keys between them', async () => {
    await open()
    expect(Array.from(document.body.querySelectorAll('[role="tab"]')).map(t => t.textContent?.trim()))
      .toEqual(['Models', 'Checks', 'AI accounts', 'Usage', 'Account'])
    tab('Usage').click()
    await flushPromises()
    expect(document.body.querySelector('[data-testid="usage-summary"]')).not.toBeNull()
    tab('Usage').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true }))
    await nextTick()
    expect(tab('Account').getAttribute('aria-selected')).toBe('true')
    const account = document.body.querySelector('[data-testid="settings-account"]')?.textContent
    expect(account).toContain('See plans')
    expect(account).toContain('Theme')
  })
})
