import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

const SettingsAPI = vi.hoisted(() => ({ changePassword: vi.fn() }))
vi.mock('@/apps/settings/services/api', async (importOriginal) => {
  const real = await importOriginal<typeof import('@/apps/settings/services/api')>()
  return { ...real, SettingsAPI }
})

import PasswordForm from '../PasswordForm.vue'

async function submit(w: ReturnType<typeof mount>, current: string, next: string, confirm: string) {
  await w.find('#password-current').setValue(current)
  await w.find('#password-new').setValue(next)
  await w.find('#password-confirm').setValue(confirm)
  await w.find('form').trigger('submit')
  await flushPromises()
}

describe('Change password', () => {
  beforeEach(() => SettingsAPI.changePassword.mockReset())

  it('has labelled fields for current, new and confirm', () => {
    const w = mount(PasswordForm)
    for (const id of ['password-current', 'password-new', 'password-confirm']) {
      expect(w.find(`label[for="${id}"]`).exists()).toBe(true)
    }
  })

  it('posts the current and new passwords and says it worked', async () => {
    SettingsAPI.changePassword.mockResolvedValue('Your password was changed.')
    const w = mount(PasswordForm)
    await submit(w, 'old-Pass1!', 'New-Pass1!', 'New-Pass1!')
    expect(SettingsAPI.changePassword).toHaveBeenCalledWith({ current_password: 'old-Pass1!', new_password: 'New-Pass1!' })
    expect(w.find('[role="status"]').text()).toBe('Your password was changed.')
    expect((w.find('#password-new').element as HTMLInputElement).value).toBe('')
  })

  it("won't send when the new passwords don't match", async () => {
    const w = mount(PasswordForm)
    await submit(w, 'old-Pass1!', 'New-Pass1!', 'Other-Pass1!')
    expect(SettingsAPI.changePassword).not.toHaveBeenCalled()
    expect(w.find('#password-confirm-error').text()).toBe("The new passwords don't match.")
  })

  it("shows the server's messages under the right fields", async () => {
    const badRequest = (data: object) => () => Promise.reject({ response: { status: 400, data } })
    SettingsAPI.changePassword.mockImplementationOnce(badRequest({ current_password: ['Your current password is wrong.'] }))
    const w = mount(PasswordForm)
    await submit(w, 'nope-Pass1!', 'New-Pass1!', 'New-Pass1!')
    expect(w.find('#password-current-error').text()).toBe('Your current password is wrong.')

    SettingsAPI.changePassword.mockImplementationOnce(badRequest({ new_password: ['This password is too common.'] }))
    await submit(w, 'old-Pass1!', 'Password1!', 'Password1!')
    expect(w.find('#password-current-error').exists()).toBe(false)
    expect(w.find('#password-new-error').text()).toBe('This password is too common.')
  })
})
