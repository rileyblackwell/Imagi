import { describe, it, expect, vi, beforeEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { useAgentStore } from '@/apps/imagi/build/stores/agentStore'
import ProjectMemoryPanel from '@/apps/imagi/build/components/molecules/sidebar/ProjectMemoryPanel.vue'
import type { ProjectMemory } from '@/apps/imagi/build/types/services'

const memory = (over: Partial<ProjectMemory> = {}): ProjectMemory => ({
  summary: 'A bakery site with online orders.',
  summary_max_chars: 1200,
  folders: [
    {
      id: 'app',
      label: 'About the app',
      entries: [{
        id: 1, path: 'app/menu', folder: 'app', title: 'Menu has <app> pages',
        body: 'Cakes, bread and coffee.', kept: false, author: 'auto', updated_at: '',
      }],
    },
    {
      id: 'decisions',
      label: 'Decisions',
      entries: [{
        id: 2, path: 'decisions/colours', folder: 'decisions', title: 'Colours are navy and coral',
        body: '', kept: true, author: 'user', updated_at: '',
      }],
    },
    { id: 'build', label: "How it's built", entries: [] },
    { id: 'preferences', label: 'How you like to work', entries: [] },
  ],
  version: 3,
  updated_at: null,
  tidied_at: null,
  changes: [
    {
      id: 9, author: 'tidy', source: null, created_at: new Date().toISOString(), undone: false,
      lines: [{ op: 'add', text: 'Menu has <app> pages', title: 'Menu has <app> pages', path: 'app/menu' }],
    },
  ],
  pending: [],
  ...over,
})

function setup(over: Partial<ProjectMemory> = {}) {
  const store = useAgentStore()
  store.projectId = '5'
  store.memory = memory(over)
  store.setMemoryViewing = vi.fn()
  const wrapper = mount(ProjectMemoryPanel, { attachTo: document.body })
  return { store, wrapper }
}

describe('Project memory panel', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    localStorage.clear()
    document.body.innerHTML = ''
  })

  it('shows the summary and each folder of titles, as plain text', () => {
    const { wrapper } = setup()
    expect(wrapper.find('[data-test="summary"]').text()).toBe('A bakery site with online orders.')
    const app = wrapper.find('[data-test="folder-app"]')
    expect(app.text()).toContain('About the app')
    // Plain text: nothing in a title is read as markup.
    expect(app.find('[data-test="entry-title"]').text()).toBe('Menu has <app> pages')
    expect(wrapper.find('[data-test="folder-build"]').text()).toContain('Nothing yet')
    // Details stay closed until a title is opened.
    expect(wrapper.find('[data-test="entry-details"]').exists()).toBe(false)
    expect(wrapper.find('[data-test="change"]').text()).toContain('Daily tidy-up')
  })

  it('opens a memory to its details and its actions', async () => {
    const { wrapper } = setup()
    await wrapper.find('[data-test="entry-1"] [data-test="entry-title"]').trigger('click')
    const details = wrapper.find('[data-test="entry-details"]')
    expect(details.text()).toContain('Cakes, bread and coffee.')
    expect(details.find('[data-test="keep"]').text()).toBe('Keep')

    await wrapper.find('[data-test="entry-2"] [data-test="entry-title"]').trigger('click')
    // One open at a time; a kept memory says what keeping does.
    expect(wrapper.findAll('[data-test="entry-details"]')).toHaveLength(1)
    expect(wrapper.find('[data-test="entry-details"]').text()).toContain('daily tidy-up leave it as it is')
    expect(wrapper.find('[data-test="keep"]').text()).toBe('Stop keeping')
  })

  it('keeps, edits and removes a memory', async () => {
    const { store, wrapper } = setup()
    store.editMemoryEntry = vi.fn().mockResolvedValue(undefined)
    store.deleteMemoryEntry = vi.fn().mockResolvedValue(undefined)
    await wrapper.find('[data-test="entry-1"] [data-test="entry-title"]').trigger('click')

    await wrapper.find('[data-test="keep"]').trigger('click')
    expect(store.editMemoryEntry).toHaveBeenCalledWith(1, { kept: true })

    await wrapper.find('[data-test="edit"]').trigger('click')
    const form = wrapper.find('[data-test="entry-1"] [data-test="entry-form"]')
    expect((form.find('input').element as HTMLInputElement).value).toBe('Menu has <app> pages')
    await form.find('input').setValue('Menu has three pages')
    await form.trigger('submit')
    await flushPromises()
    expect(store.editMemoryEntry).toHaveBeenLastCalledWith(1, { title: 'Menu has three pages', body: 'Cakes, bread and coffee.' })
    expect(wrapper.find('[data-test="entry-form"]').exists()).toBe(false)
    // Still open after saving, with its actions.
    await wrapper.find('[data-test="remove"]').trigger('click')
    expect(store.deleteMemoryEntry).toHaveBeenCalledWith(1)
  })

  it('adds a memory to a folder, and asks for a title first', async () => {
    const { store, wrapper } = setup()
    store.addMemoryEntry = vi.fn().mockResolvedValue(undefined)
    await wrapper.find('[aria-label="Add a memory to How it\'s built"]').trigger('click')
    const form = wrapper.find('[data-test="folder-build"] [data-test="entry-form"]')
    expect(form.exists()).toBe(true)
    expect(document.activeElement).toBe(form.find('input').element)

    await form.trigger('submit')
    expect(store.addMemoryEntry).not.toHaveBeenCalled()
    expect(wrapper.find('[role="alert"]').text()).toBe('Give the memory a title.')

    await form.find('input').setValue('  Uses Django and React ')
    await form.find('textarea').setValue('Orders go through the backend.')
    await form.trigger('submit')
    await flushPromises()
    expect(store.addMemoryEntry).toHaveBeenCalledWith({
      folder: 'build', title: 'Uses Django and React', body: 'Orders go through the backend.',
    })
    expect(wrapper.find('[data-test="entry-form"]').exists()).toBe(false)
  })

  it('edits the summary, and only one form is open at a time', async () => {
    const { store, wrapper } = setup()
    store.saveMemorySummary = vi.fn().mockResolvedValue(undefined)
    await wrapper.find('[aria-label="Add a memory to Decisions"]').trigger('click')
    await wrapper.find('[aria-label="Edit the summary"]').trigger('click')
    expect(wrapper.findAll('form')).toHaveLength(1)

    const form = wrapper.find('[data-test="summary-form"]')
    expect(form.text()).toContain('/ 1,200 characters')
    await form.find('textarea').setValue('A bakery site.')
    await form.trigger('submit')
    await flushPromises()
    expect(store.saveMemorySummary).toHaveBeenCalledWith('A bakery site.')
  })

  it('says when there is no summary yet, and shows what failed', async () => {
    const { store, wrapper } = setup({ summary: '' })
    expect(wrapper.text()).toContain('No summary yet. The daily tidy-up writes one, or you can.')
    store.undoMemoryChange = vi.fn().mockRejectedValue({ response: { data: { error: 'That memory has changed since.' } } })
    const undo = wrapper.findAll('button').find(b => b.text() === 'Undo')!
    await undo.trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').text()).toBe('That memory has changed since.')
  })

  it('marks memories saved on their own since the last look', () => {
    localStorage.setItem('imagi.memorySeen.5', '2')
    const store = useAgentStore()
    store.projectId = '5'
    store.memory = memory()
    // What the store read when the project opened.
    store.memorySeenVersion = 2
    store.setMemoryViewing = vi.fn()
    const wrapper = mount(ProjectMemoryPanel)
    const fresh = wrapper.find('[data-test="entry-1"] [data-test="entry-title"]')
    expect(fresh.classes().join(' ')).toContain('--sl-cool')
    const seen = wrapper.find('[data-test="entry-2"] [data-test="entry-title"]')
    expect(seen.classes().join(' ')).not.toContain('--sl-cool')
  })
})
