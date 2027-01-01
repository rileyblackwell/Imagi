import { describe, it, expect } from 'vitest'
import { editedLabel } from '../editedLabel'

describe('editedLabel', () => {
  const now = new Date('2026-10-08T12:00:00Z')
  const ago = (ms: number) => new Date(now.getTime() - ms).toISOString()
  const MIN = 60_000
  const HOUR = 60 * MIN
  const DAY = 24 * HOUR

  it('says nothing without a usable timestamp', () => {
    expect(editedLabel(undefined, now)).toBe('')
    expect(editedLabel('not a date', now)).toBe('')
  })

  it('reads recent work in minutes and hours', () => {
    expect(editedLabel(ago(20 * 1000), now)).toBe('Edited just now')
    expect(editedLabel(ago(MIN), now)).toBe('Edited 1 minute ago')
    expect(editedLabel(ago(12 * MIN), now)).toBe('Edited 12 minutes ago')
    expect(editedLabel(ago(HOUR), now)).toBe('Edited 1 hour ago')
    expect(editedLabel(ago(5 * HOUR), now)).toBe('Edited 5 hours ago')
  })

  it('reads older work in days, then as a date', () => {
    expect(editedLabel(ago(DAY + HOUR), now)).toBe('Edited yesterday')
    expect(editedLabel(ago(3 * DAY), now)).toBe('Edited 3 days ago')
    const lastMonth = ago(30 * DAY)
    expect(editedLabel(lastMonth, now)).toBe(
      `Edited ${new Date(lastMonth).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}`,
    )
    expect(editedLabel('2024-03-02T12:00:00Z', now)).toMatch(/2024/)
  })
})
