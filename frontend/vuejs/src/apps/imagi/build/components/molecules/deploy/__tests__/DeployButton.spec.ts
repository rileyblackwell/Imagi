import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises, type VueWrapper } from '@vue/test-utils'

const { status, start, Unavailable } = vi.hoisted(() => ({
  status: vi.fn(),
  start: vi.fn(),
  Unavailable: class DeployUnavailableError extends Error {},
}))

vi.mock('../../../../services/deployService', () => ({
  DeployService: { status, start },
  DeployUnavailableError: Unavailable,
}))

import DeployButton from '../DeployButton.vue'

const OFF = {
  available: false,
  message: "One-click deploy isn't switched on yet. It's coming soon.",
  siteName: 'my-coffee-shop',
  deployment: null,
}
const ON = { ...OFF, available: true, message: null }

describe('DeployButton', () => {
  let wrapper: VueWrapper

  async function mountWith(answer: object) {
    status.mockResolvedValue(answer)
    wrapper = mount(DeployButton, { props: { projectId: '7' }, attachTo: document.body })
    await flushPromises()
  }

  async function openPanel() {
    await wrapper.find('[data-testid="deploy-button"]').trigger('click')
    await flushPromises()
  }

  beforeEach(() => vi.clearAllMocks())
  afterEach(() => {
    wrapper?.unmount()
    vi.useRealTimers()
  })

  it('says deploying is coming soon and keeps the button off', async () => {
    await mountWith(OFF)
    expect(wrapper.find('[data-testid="deploy-button"]').text()).toBe('Deploy')
    await openPanel()
    expect(wrapper.find('[data-testid="deploy-not-available"]').text()).toContain('coming soon')
    expect((wrapper.find('[data-testid="deploy-site-name"]').element as HTMLInputElement).value).toBe('my-coffee-shop')
    expect(wrapper.find('[data-testid="deploy-start"]').attributes('disabled')).toBeDefined()
  })

  it('starts a deploy with the site name and shows it going online', async () => {
    await mountWith(ON)
    start.mockResolvedValue({ siteName: 'coffee', status: 'deploying', url: null, message: null, startedAt: null, liveAt: null })
    await openPanel()
    await wrapper.find('[data-testid="deploy-site-name"]').setValue('coffee')
    await wrapper.find('[data-testid="deploy-start"]').trigger('click')
    await flushPromises()
    expect(start).toHaveBeenCalledWith('7', 'coffee')
    expect(wrapper.find('[data-testid="deploy-working"]').exists()).toBe(true)
    expect(wrapper.find('[data-testid="deploy-button"]').text()).toBe('Deploying')
  })

  it('checks again while the app goes online, then shows the address', async () => {
    vi.useFakeTimers()
    status.mockResolvedValueOnce({ ...ON, deployment: { siteName: 'my-coffee-shop', status: 'deploying', url: null, message: null, startedAt: null, liveAt: null } })
    wrapper = mount(DeployButton, { props: { projectId: '7' }, attachTo: document.body })
    await flushPromises()
    status.mockResolvedValue({ ...ON, deployment: { siteName: 'my-coffee-shop', status: 'live', url: 'https://my-coffee-shop.up.railway.app', message: null, startedAt: null, liveAt: null } })
    await vi.advanceTimersByTimeAsync(5000)
    await flushPromises()
    expect(status).toHaveBeenCalledTimes(2)
    vi.useRealTimers()
    expect(wrapper.find('[data-testid="deploy-button"]').text()).toBe('Live')
    await openPanel()
    const link = wrapper.find('[data-testid="deploy-live"] a')
    expect(link.attributes('href')).toBe('https://my-coffee-shop.up.railway.app')
    expect(link.attributes('rel')).toContain('noopener')
    expect(link.text()).toBe('my-coffee-shop.up.railway.app')
  })

  it('shows what went wrong in plain words', async () => {
    await mountWith({ ...ON, deployment: { siteName: 'x-app', status: 'failed', url: null, message: "Your app couldn't go online just now.", startedAt: null, liveAt: null } })
    await openPanel()
    expect(wrapper.find('[data-testid="deploy-failed"]').text()).toContain("couldn't go online")
    expect(wrapper.find('[data-testid="deploy-start"]').text()).toBe('Try again')
  })

  it('shows a refused site name', async () => {
    await mountWith(ON)
    start.mockRejectedValue(new Error('That site name is taken. Try another one.'))
    await openPanel()
    await wrapper.find('[data-testid="deploy-start"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-testid="deploy-start-error"]').text()).toContain('taken')
  })

  it('turns the button off if the server says deploying is off', async () => {
    await mountWith(ON)
    start.mockRejectedValue(new Unavailable("One-click deploy isn't switched on yet."))
    await openPanel()
    await wrapper.find('[data-testid="deploy-start"]').trigger('click')
    await flushPromises()
    expect(wrapper.find('[data-testid="deploy-not-available"]').exists()).toBe(true)
    expect(wrapper.find('[data-testid="deploy-start"]').attributes('disabled')).toBeDefined()
  })

  it('does not start with a name that cannot be used', async () => {
    await mountWith(ON)
    await openPanel()
    await wrapper.find('[data-testid="deploy-site-name"]').setValue('No Spaces!')
    expect(wrapper.find('[data-testid="deploy-start"]').attributes('disabled')).toBeDefined()
  })
})
