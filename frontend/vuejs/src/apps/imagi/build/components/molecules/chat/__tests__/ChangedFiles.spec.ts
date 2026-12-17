import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ChangedFiles from '../ChangedFiles.vue'

const changes = [
  { path: 'frontend/src/apps/home/views/Home.tsx', change: 'updated' as const, added: 1, removed: 1, diff: '@@ -1,2 +1,2 @@\n-Hello\n+Welcome\n keep\n' },
  { path: 'frontend/src/components/BookingForm.tsx', change: 'added' as const, added: 2, removed: 0, diff: '@@ -0,0 +1,2 @@\n+a\n+b\n', truncated: true },
]

describe('ChangedFiles', () => {
  it('names each change in plain words, with no paths showing', () => {
    const wrapper = mount(ChangedFiles, { props: { changes } })
    expect(wrapper.findAll('.changed-files__name').map(n => n.text())).toEqual(['Home page', 'Booking form'])
    expect(wrapper.findAll('.changed-files__tag').map(n => n.text())).toEqual(['Updated', 'New'])
    expect(wrapper.text()).not.toContain('frontend/')
    expect(wrapper.find('.changed-files__name').attributes('title')).toBe(changes[0]!.path)
  })

  it('keeps the code hidden until asked', async () => {
    const wrapper = mount(ChangedFiles, { props: { changes } })
    expect(wrapper.find('.changed-files__code').exists()).toBe(false)
    const toggle = wrapper.findAll('.changed-files__toggle')[0]!
    expect(toggle.text()).toBe('Show code')
    await toggle.trigger('click')
    expect(wrapper.find('.changed-files__code').text()).toContain('+Welcome')
    expect(wrapper.find('.changed-files__del').text()).toBe('-Hello')
    expect(toggle.text()).toBe('Hide code')
  })

  it('says when a long change was cut short', async () => {
    const wrapper = mount(ChangedFiles, { props: { changes } })
    await wrapper.findAll('.changed-files__toggle')[1]!.trigger('click')
    expect(wrapper.find('.changed-files__cut').exists()).toBe(true)
  })

  it('lists older replies by name, with nothing to open', () => {
    const wrapper = mount(ChangedFiles, { props: { paths: ['backend/api/models.py'] } })
    expect(wrapper.find('.changed-files__name').text()).toBe('Saved data')
    expect(wrapper.find('.changed-files__toggle').exists()).toBe(false)
  })

  it('draws nothing when nothing changed', () => {
    const wrapper = mount(ChangedFiles, { props: { changes: [] } })
    expect(wrapper.find('.changed-files').exists()).toBe(false)
  })
})
