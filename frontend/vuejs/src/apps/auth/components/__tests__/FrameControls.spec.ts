import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import { PasswordInput, RequirementItem } from '@/apps/auth/components'

describe('auth controls in the Frame look', () => {
  it('draws the password field as a hairline field with a visible label and a show toggle', async () => {
    const w = mount(PasswordInput, { props: { id: 'pw', label: 'Password' } })
    const input = w.find('input')
    expect(input.classes()).toContain('af-input')
    expect(w.find('label[for="pw"]').text()).toBe('Password')
    expect(w.find('label').classes()).not.toContain('sr-only')
    expect(w.find('.fa-lock').exists()).toBe(false)
    expect(input.attributes('type')).toBe('password')
    await w.find('button[aria-label="Show password"]').trigger('click')
    expect(input.attributes('type')).toBe('text')
    expect(w.find('button').attributes('aria-label')).toBe('Hide password')
  })

  it('marks a met password requirement with the green status dot', () => {
    const unmet = mount(RequirementItem, { props: { text: 'One number', checked: false } })
    const met = mount(RequirementItem, { props: { text: 'One number', checked: true } })
    expect(unmet.classes()).not.toContain('af-req--met')
    expect(met.classes()).toContain('af-req--met')
    expect(met.text()).toBe('One number')
  })
})
