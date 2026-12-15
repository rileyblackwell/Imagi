import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import WorkspaceViewSwitcher from '../WorkspaceViewSwitcher.vue'

describe('WorkspaceViewSwitcher', () => {
  it('offers the three views a phone switches between', () => {
    const wrapper = mount(WorkspaceViewSwitcher, { props: { current: 'coordinator' } })
    expect(wrapper.findAll('button').map(b => b.text())).toEqual(['Coordinator', 'Threads', 'Preview'])
  })

  it('marks the view that is showing', () => {
    const wrapper = mount(WorkspaceViewSwitcher, { props: { current: 'threads' } })
    const pressed = wrapper.findAll('button').map(b => b.attributes('aria-pressed'))
    expect(pressed).toEqual(['false', 'true', 'false'])
  })

  it('asks for the view that was tapped', async () => {
    const wrapper = mount(WorkspaceViewSwitcher, { props: { current: 'coordinator' } })
    await wrapper.findAll('button')[2].trigger('click')
    expect(wrapper.emitted('select')).toEqual([['preview']])
  })

  it('shows what waits in the coordinator and what is working in threads', () => {
    const wrapper = mount(WorkspaceViewSwitcher, {
      props: { current: 'preview', coordinatorCount: 2, threadsCount: 3 },
    })
    expect(wrapper.findAll('.ws-view-count').map(c => c.text())).toEqual(['2', '3'])
  })

  it('fills its strip when stretched, the three choices sharing the width', () => {
    const wrapper = mount(WorkspaceViewSwitcher, { props: { current: 'preview', stretch: true } })
    expect(wrapper.classes()).toEqual(expect.arrayContaining(['flex', 'w-full']))
    expect(wrapper.findAll('button').every((b) => b.classes().includes('flex-1'))).toBe(true)
  })

  it('lets each choice take its own word first when it shares a row', () => {
    const wrapper = mount(WorkspaceViewSwitcher, {
      props: { current: 'threads', stretch: true, snug: true },
    })
    const buttons = wrapper.findAll('button')
    expect(buttons.every((b) => b.classes().includes('flex-auto'))).toBe(true)
    expect(buttons.some((b) => b.classes().includes('flex-1'))).toBe(false)
  })
})
