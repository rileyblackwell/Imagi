import { describe, it, expect, vi } from 'vitest'
import { ref } from 'vue'
import { mount, flushPromises, RouterLinkStub } from '@vue/test-utils'

vi.mock('@/apps/imagi/shared', () => ({
  useProjectFromSlug: () => ({
    project: ref({ id: 7, name: 'Ticker Insights', description: 'A stock tracker.' }),
    isLoading: ref(false),
  }),
}))

vi.mock('@/apps/imagi/build/services/projectService', () => ({
  ProjectService: { getProjectStatus: vi.fn().mockResolvedValue({ generation_status: 'completed' }) },
}))

vi.mock('@/shared/layouts', () => ({
  DefaultLayout: { template: '<div><slot /></div>' },
}))

import ProjectHub from '../ProjectHub.vue'

/**
 * Build is the one module today, so the hub shows it alone: no empty second
 * column waiting for tools that aren't there.
 */
describe('ProjectHub', () => {
  it('shows Build as the only module, in a column of its own', async () => {
    const wrapper = mount(ProjectHub, {
      props: { projectName: 'ticker-insights' },
      global: { stubs: { RouterLink: RouterLinkStub } },
    })
    await flushPromises()

    const halves = wrapper.findAll('.hub-half')
    expect(halves).toHaveLength(1)
    const [build] = halves
    expect(build.find('.hub-half__label').text()).toContain('Build')
    expect(build.find('.hub-half__label').text()).toContain('the app')
    expect(build.findAll('.module--feature .sl-card__title').map(t => t.text())).toEqual(['Build'])
    expect(wrapper.findAll('.module--row')).toHaveLength(0)
    wrapper.unmount()
  })
})
