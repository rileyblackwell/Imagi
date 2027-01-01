import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const getProjectPicture = vi.fn()
vi.mock('@/apps/imagi/build/services/projectService', () => ({
  ProjectService: { getProjectPicture: (id: string, have?: string) => getProjectPicture(id, have) },
}))

import ProjectPicture from '../molecules/cards/ProjectPicture.vue'

/** The server takes the pictures; the card shows what there is and asks again
 * while a newer one is on its way. */
describe('ProjectPicture', () => {
  const image = new Blob(['jpeg'])
  let made = 0
  const revoke = vi.fn()

  beforeEach(() => {
    vi.useFakeTimers()
    made = 0
    revoke.mockReset()
    getProjectPicture.mockReset()
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: () => `blob:${++made}`, revokeObjectURL: revoke }))
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('shows the picture and asks no more when it is up to date', async () => {
    getProjectPicture.mockResolvedValue({ image, version: 'v1', updating: false })
    const wrapper = mount(ProjectPicture, { props: { projectId: 7 } })
    await flushPromises()
    expect(getProjectPicture).toHaveBeenCalledWith('7', undefined)
    expect(wrapper.find('img').attributes('src')).toBe('blob:1')
    await vi.advanceTimersByTimeAsync(60_000)
    expect(getProjectPicture).toHaveBeenCalledTimes(1)
  })

  it('opens with the last picture already up when the page is visited again', async () => {
    getProjectPicture.mockResolvedValue({ image, version: 'v1', updating: false })
    const first = mount(ProjectPicture, { props: { projectId: 20 } })
    await flushPromises()
    first.unmount()
    expect(revoke).not.toHaveBeenCalledWith('blob:1')

    getProjectPicture.mockReturnValue(new Promise(() => {}))
    const again = mount(ProjectPicture, { props: { projectId: 20 } })
    expect(again.find('img').attributes('src')).toBe('blob:1')
  })

  it('says one is being taken, then shows it', async () => {
    getProjectPicture.mockResolvedValueOnce({ image: null, updating: true }).mockResolvedValue({ image, version: 'v1', updating: false })
    const wrapper = mount(ProjectPicture, { props: { projectId: 11 } })
    await flushPromises()
    expect(wrapper.text()).toBe('Taking a picture…')
    await vi.advanceTimersByTimeAsync(3000)
    expect(wrapper.find('img').exists()).toBe(true)
  })

  it('keeps the last picture up while a newer one is taken', async () => {
    getProjectPicture.mockResolvedValueOnce({ image, version: 'v1', updating: true }).mockResolvedValue({ image, version: 'v1', updating: false })
    const wrapper = mount(ProjectPicture, { props: { projectId: 12 } })
    await flushPromises()
    expect(wrapper.find('img').attributes('src')).toBe('blob:1')
    await vi.advanceTimersByTimeAsync(3000)
    expect(wrapper.find('img').attributes('src')).toBe('blob:2')
    expect(revoke).toHaveBeenCalledWith('blob:1')
  })

  it('stops asking after a while, and once the card has gone', async () => {
    getProjectPicture.mockResolvedValue({ image: null, updating: true })
    const wrapper = mount(ProjectPicture, { props: { projectId: 13 } })
    await vi.advanceTimersByTimeAsync(600_000)
    expect(getProjectPicture).toHaveBeenCalledTimes(50)
    expect(wrapper.text()).toBe('No picture yet')

    getProjectPicture.mockClear()
    const other = mount(ProjectPicture, { props: { projectId: 14 } })
    await flushPromises()
    other.unmount()
    await vi.advanceTimersByTimeAsync(60_000)
    expect(getProjectPicture).toHaveBeenCalledTimes(1)
  })

  it('leaves a quiet space when the picture cannot be fetched', async () => {
    getProjectPicture.mockRejectedValue(new Error('offline'))
    const wrapper = mount(ProjectPicture, { props: { projectId: 15 } })
    await flushPromises()
    expect(wrapper.text()).toBe('No picture yet')
  })
})
