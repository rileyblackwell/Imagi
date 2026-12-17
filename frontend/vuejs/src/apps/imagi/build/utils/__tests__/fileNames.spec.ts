import { describe, it, expect } from 'vitest'
import { describeFile, humanize } from '../fileNames'

describe('describeFile', () => {
  it('names pages by what they are', () => {
    expect(describeFile('frontend/src/apps/home/views/Home.tsx')).toBe('Home page')
    expect(describeFile('frontend/src/AboutUsView.tsx')).toBe('About us page')
    expect(describeFile('frontend/src/pages/ContactPage.tsx')).toBe('Contact page')
  })

  it('names other parts in plain words', () => {
    expect(describeFile('frontend/src/components/BookingForm.tsx')).toBe('Booking form')
    expect(describeFile('frontend/src/components/BookingForm/index.tsx')).toBe('Booking form')
    expect(describeFile('frontend/src/stores/cartStore.ts')).toBe('Cart data')
    expect(describeFile('frontend/src/router/index.tsx')).toBe('Page links')
    expect(describeFile('frontend/src/index.css')).toBe('Styles')
    expect(describeFile('frontend/package.json')).toBe('Add-ons list')
  })

  it('names backend files by their job', () => {
    expect(describeFile('backend/api/models.py')).toBe('Saved data')
    expect(describeFile('backend/api/views.py')).toBe('Server')
    expect(describeFile('backend/api/migrations/0002_booking.py')).toBe('Database update')
    expect(describeFile('backend/api/tests/test_booking.py')).toBe('Checks')
  })

  it('never shows a path or file extension', () => {
    for (const p of ['a/b/WeirdThing.tsx', 'x/helpers.ts', 'y/my_utils.py', 'README.md']) {
      const name = describeFile(p)
      expect(name).not.toMatch(/[/\\]|\.(tsx?|py|md)$/)
    }
  })
})

describe('humanize', () => {
  it('splits words and uses sentence case', () => {
    expect(humanize('BookingForm')).toBe('Booking form')
    expect(humanize('my_utils')).toBe('My utils')
    expect(humanize('FAQSection')).toBe('Faq section')
  })
})
