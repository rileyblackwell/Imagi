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

  it('says when the app has something to ask, for a phone showing the chat', () => {
    const wrapper = mount(WorkspaceViewSwitcher, { props: { current: 'coordinator', previewCount: 1 } })
    expect(wrapper.findAll('button')[2].find('.ws-view-count').text()).toBe('1')
  })

  it('is the shared switch, and fills its strip when stretched', () => {
    const classes = (stretch: boolean) =>
      mount(WorkspaceViewSwitcher, { props: { current: 'preview', stretch } }).classes()
    expect(classes(false)).toEqual(['ws-views', 'switch'])
    expect(classes(true)).toEqual(['ws-views', 'switch', 'switch--fill'])
  })
})
