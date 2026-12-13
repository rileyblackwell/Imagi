import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const SettingsAPI = vi.hoisted(() => ({
  listConnectors: vi.fn(),
  addConnector: vi.fn(),
  removeConnector: vi.fn(),
}))
vi.mock('@/apps/settings/services/api', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/apps/settings/services/api')>()
  return { ...real, SettingsAPI }
})

import ConnectorsSection from '../ConnectorsSection.vue'

const STRIPE = { id: 1, name: 'Stripe', url: 'https://mcp.stripe.com', created_at: '2026-12-13T10:00:00Z' }

async function fill(w: ReturnType<typeof mount>, name: string, url: string) {
  await w.find('#connector-name').setValue(name)
  await w.find('#connector-url').setValue(url)
  await w.find('form').trigger('submit')
  await flushPromises()
}

describe('Settings > Connectors', () => {
  beforeEach(() => {
    SettingsAPI.listConnectors.mockReset().mockResolvedValue([{ ...STRIPE }])
    SettingsAPI.addConnector.mockReset()
    SettingsAPI.removeConnector.mockReset().mockResolvedValue(undefined)
  })

  it('explains connectors in plain words and lists yours', async () => {
    const w = mount(ConnectorsSection)
    await flushPromises()
    expect(w.find('h2').text()).toBe('Connectors')
    expect(w.text()).toContain('Connect services like Stripe so the apps you build can use them.')
    expect(w.text()).toContain('The apps you build will be able to use them soon.')
    const rows = w.findAll('.connector')
    expect(rows).toHaveLength(1)
    expect(rows[0].text()).toContain('Stripe')
    expect(rows[0].text()).toContain('https://mcp.stripe.com')
    for (const word of ['MCP', 'OAuth', 'API', 'token']) expect(w.text()).not.toContain(word)
  })

  it('checks the fields before asking the server', async () => {
    const w = mount(ConnectorsSection)
    await flushPromises()
    await fill(w, '', '')
    expect(w.find('#connector-name-error').text()).toBe('Give it a name.')
    expect(w.find('#connector-url-error').text()).toBe('Enter the web address.')

    await fill(w, 'Stripe', 'http://example.com')
    expect(w.find('#connector-name-error').exists()).toBe(false)
    expect(w.find('#connector-url-error').text()).toContain('https://')
    expect(SettingsAPI.addConnector).not.toHaveBeenCalled()
  })

  it('adds a connector and clears the form', async () => {
    SettingsAPI.listConnectors.mockResolvedValue([])
    SettingsAPI.addConnector.mockResolvedValue({ ...STRIPE, id: 2, name: 'Shop', url: 'https://shop.example.com/mcp' })
    const w = mount(ConnectorsSection)
    await flushPromises()
    expect(w.find('.connector-empty').exists()).toBe(true)
    await fill(w, 'Shop', 'https://shop.example.com/mcp')
    expect(SettingsAPI.addConnector).toHaveBeenCalledWith({ name: 'Shop', url: 'https://shop.example.com/mcp' })
    expect(w.findAll('.connector')).toHaveLength(1)
    expect((w.find('#connector-name').element as HTMLInputElement).value).toBe('')
  })

  it("shows the server's field messages", async () => {
    SettingsAPI.addConnector.mockRejectedValue({ response: { status: 400, data: { url: ['That address is already added.'] } } })
    const w = mount(ConnectorsSection)
    await flushPromises()
    await fill(w, 'Stripe', 'https://mcp.stripe.com')
    expect(w.find('#connector-url-error').text()).toBe('That address is already added.')
  })

  it('asks before removing, and removes on confirm', async () => {
    const w = mount(ConnectorsSection)
    await flushPromises()
    await w.find('.connector__remove').trigger('click')
    expect(SettingsAPI.removeConnector).not.toHaveBeenCalled()
    expect(w.text()).toContain('Remove Stripe?')

    await w.findAll('button').find((b) => b.text() === 'Keep')!.trigger('click')
    expect(w.find('.connector__confirm').exists()).toBe(false)

    await w.find('.connector__remove').trigger('click')
    await w.find('.connector__confirm').trigger('click')
    await flushPromises()
    expect(SettingsAPI.removeConnector).toHaveBeenCalledWith(1)
    expect(w.findAll('.connector')).toHaveLength(0)
  })
})
