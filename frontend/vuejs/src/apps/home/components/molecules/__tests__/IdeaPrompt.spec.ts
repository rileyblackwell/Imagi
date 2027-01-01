import { describe, it, expect, beforeEach, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const push = vi.fn()
const auth = { isAuthenticated: false }
vi.mock('vue-router', () => ({
  useRouter: () => ({
    push,
    resolve: ({ name }: { name: string }) => ({
      fullPath: name === 'project-create' ? '/imagi/projects/new' : '/imagi/projects',
    }),
  }),
}))
vi.mock('@/shared/stores/auth', () => ({ useAuthStore: () => auth }))

import IdeaPrompt from '../IdeaPrompt.vue'
import { peekPendingIdea, savePendingIdea } from '@/apps/home/utils/pendingIdea'

/**
 * The prompt replaces the home page's "Start building" button, so it has to do
 * everything the button did, and also open the create page with what they typed,
 * through sign-in if needed.
 */
describe('IdeaPrompt', () => {
  beforeEach(() => {
    sessionStorage.clear()
    push.mockClear()
    auth.isAuthenticated = false
  })

  it('sends signed-out visitors to sign in, then on to the create page, with the idea kept', async () => {
    const wrapper = mount(IdeaPrompt)
    await wrapper.find('textarea').setValue('A booking site for my dog-grooming studio')
    await wrapper.find('form').trigger('submit')
    expect(peekPendingIdea()).toBe('A booking site for my dog-grooming studio')
    expect(push).toHaveBeenCalledWith({ name: 'login', query: { redirect: '/imagi/projects/new' } })
  })

  it('sends signed-out visitors who typed nothing to the projects page after sign-in', async () => {
    const wrapper = mount(IdeaPrompt)
    await wrapper.find('textarea').setValue('   ')
    await wrapper.find('form').trigger('submit')
    expect(push).toHaveBeenCalledWith({ name: 'login', query: { redirect: '/imagi/projects' } })
  })

  it('sends signed-in visitors straight to the create page with their idea', async () => {
    auth.isAuthenticated = true
    const wrapper = mount(IdeaPrompt)
    await wrapper.find('textarea').setValue('An online shop for hot sauce')
    await wrapper.find('textarea').trigger('keydown', { key: 'Enter' })
    expect(peekPendingIdea()).toBe('An online shop for hot sauce')
    expect(push).toHaveBeenCalledWith({ name: 'project-create' })
  })

  it('opens the projects page when submitted empty, like the old button', async () => {
    auth.isAuthenticated = true
    savePendingIdea('stale idea')
    const wrapper = mount(IdeaPrompt)
    await wrapper.find('form').trigger('submit')
    expect(peekPendingIdea()).toBe('')
    expect(push).toHaveBeenCalledWith({ name: 'projects' })
  })

  it('does not submit on Shift+Enter', async () => {
    const wrapper = mount(IdeaPrompt)
    await wrapper.find('textarea').trigger('keydown', { key: 'Enter', shiftKey: true })
    expect(push).not.toHaveBeenCalled()
  })

  it('fills the box from a suggestion and reports engagement', async () => {
    const wrapper = mount(IdeaPrompt, {
      props: { suggestions: [{ label: 'Online store', text: 'An online store that sells ' }] }
    })
    await wrapper.find('.idea__chip').trigger('click')
    expect((wrapper.find('textarea').element as HTMLTextAreaElement).value).toBe('An online store that sells ')
    expect(wrapper.emitted('engage')).toBeTruthy()
  })

  it('restores an idea from earlier in the session only when asked to', async () => {
    savePendingIdea('A subscription box for tea')
    const plain = mount(IdeaPrompt)
    const restoring = mount(IdeaPrompt, { props: { restore: true } })
    await flushPromises()
    expect((plain.find('textarea').element as HTMLTextAreaElement).value).toBe('')
    expect((restoring.find('textarea').element as HTMLTextAreaElement).value).toBe('A subscription box for tea')
    expect(restoring.emitted('engage')).toBeTruthy()
  })

  it('rests the light under the submit button and slides it to the button pointed at', async () => {
    const at = { form: [0, 700], chip: [20, 120], submit: [560, 680] }
    const spy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (this: HTMLElement) {
      const [left, right] = this.matches('form') ? at.form : this.matches('.idea__chip') ? at.chip : at.submit
      return { left, right } as DOMRect
    })
    const wrapper = mount(IdeaPrompt, { props: { suggestions: [{ label: 'Website', text: 'A website for ' }] } })
    const glow = wrapper.find('.lit-glow').element as HTMLElement
    expect([glow.style.left, glow.style.right]).toEqual(['546px', '6px'])
    await wrapper.find('.idea__chip').trigger('pointerover')
    expect([glow.style.left, glow.style.right]).toEqual(['6px', '566px'])
    await wrapper.find('form').trigger('pointerleave')
    expect(glow.style.left).toBe('546px')
    spy.mockRestore()
  })

  it('draws suggestion chips as small second buttons with unique descriptive IDs', () => {
    const wrapper = mount(IdeaPrompt, {
      props: {
        inputId: 'hero-idea',
        suggestions: [
          { label: 'Online store', text: 'An online store that sells ' },
          { label: 'Local service', text: 'A booking site for my ' },
        ],
      },
    })
    const chips = wrapper.findAll('.idea__chip')
    expect(chips[0].attributes('id')).toBe('hero-idea-suggestion-0')
    expect(chips[1].attributes('id')).toBe('hero-idea-suggestion-1')
    expect(chips[0].classes()).toEqual(expect.arrayContaining(['btn', 'btn--second', 'btn--sm']))
    expect(wrapper.find('button[type="submit"]').attributes('id')).toBe('hero-idea-submit')
  })
})
