import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import StarterDesign from '../molecules/brief/StarterDesign.vue'
import { emptyDesign, CUSTOM_SCHEME_ID, type StarterDesign as Design } from '../../utils/projectBrief'

/**
 * How does it look asks two things, each in a dropdown: a style and a colour
 * scheme. Both start on "Let Imagi choose", and the large preview only
 * appears once something is picked.
 */
describe('StarterDesign', () => {
  const mountWith = (value: Partial<Design> = {}) =>
    mount(StarterDesign, {
      props: { modelValue: { ...emptyDesign(), ...value }, appName: 'Ticker Insights', appDescription: 'A stock tracker. With charts.' },
    })
  const lastValue = (w: ReturnType<typeof mountWith>) => {
    const events = w.emitted('update:modelValue') as Design[][]
    return events[events.length - 1][0]
  }
  const optionTexts = (w: ReturnType<typeof mountWith>, id: string) =>
    w.findAll(`#${id} option`).map((o) => o.text())

  it('shows a Style and a Colours dropdown, each starting on Let Imagi choose', () => {
    const w = mountWith()
    expect(w.find('label[for="design-style"]').text()).toBe('Style')
    expect(w.find('label[for="design-colour"]').text()).toBe('Colours')
    const styles = optionTexts(w, 'design-style')
    const colours = optionTexts(w, 'design-colour')
    expect(styles).toHaveLength(10)
    expect(colours).toHaveLength(10)
    expect(styles[0]).toBe('Let Imagi choose')
    expect(colours[0]).toBe('Let Imagi choose')
    expect(styles).toContain('Friendly')
    expect(colours).toContain('Midnight (dark)')
    expect(colours[colours.length - 1]).toBe('Your brand colour')
    expect((w.find('#design-style').element as HTMLSelectElement).value).toBe('')
    // No picture per style any more: the page's own preview shows the pick.
    expect(w.find('.tile').exists()).toBe(false)
  })

  it('keeps each dropdown\'s text clear of its mark and chevron', () => {
    // .projects-page .pm-field sets its own padding and size, so the
    // dropdowns' room for the mark and chevron has to be important.
    const w = mountWith()
    for (const id of ['design-style', 'design-colour']) {
      const classes = w.find(`#${id}`).classes()
      expect(classes).toEqual(expect.arrayContaining(['!pl-[3rem]', '!pr-[2.5rem]', '!text-[14.5px]']))
    }
  })

  it('picks a style from the dropdown and goes back to Let Imagi choose', async () => {
    const w = mountWith()
    await w.find('#design-style').setValue('friendly')
    expect(lastValue(w).style).toBe('friendly')

    const picked = mountWith({ style: 'friendly' })
    expect((picked.find('#design-style').element as HTMLSelectElement).value).toBe('friendly')
    expect(picked.find('#design-style-line').text()).toMatch(/\S/)
    await picked.find('#design-style').setValue('')
    expect(lastValue(picked).style).toBeNull()
  })

  it('picks colours from the dropdown and says whether the app is light or dark', async () => {
    const w = mountWith()
    await w.find('#design-colour').setValue('forest')
    expect(lastValue(w).scheme).toBe('forest')
    expect(mountWith({ scheme: 'forest' }).find('#design-colour-line').text()).toBe('A light app.')
    expect(mountWith({ scheme: 'midnight' }).find('#design-colour-line').text()).toBe('A dark app.')
  })

  it('shows the large preview only once something is picked', () => {
    expect(mountWith().find('.preview').exists()).toBe(false)
    expect(mountWith().text()).toContain('Imagi chooses a look')
    expect(mountWith({ scheme: 'ocean' }).find('.preview').exists()).toBe(true)
  })

  it('leaves the large preview to the page when asked', () => {
    const w = mount(StarterDesign, {
      props: { modelValue: { ...emptyDesign(), style: 'bold' }, hidePreview: true, compact: true },
    })
    expect(w.find('.preview').exists()).toBe(false)
    expect(w.text()).not.toContain('Imagi chooses a look')
    expect(w.find('.design').classes()).toContain('design--compact')
  })

  it('opens the brand colour picker for Your brand colour', async () => {
    const w = mountWith()
    expect(w.find('.brand').exists()).toBe(false)
    await w.find('#design-colour').setValue(CUSTOM_SCHEME_ID)
    expect(lastValue(w).scheme).toBe(CUSTOM_SCHEME_ID)
    expect(mountWith({ scheme: CUSTOM_SCHEME_ID }).find('.brand').exists()).toBe(true)
  })

  it('keeps the note box folded until asked for', async () => {
    const w = mountWith()
    expect(w.find('textarea').exists()).toBe(false)
    await w.find('.note-btn').trigger('click')
    expect(w.find('textarea').exists()).toBe(true)
    expect(mountWith({ notes: 'Earthy' }).find('textarea').exists()).toBe(true)
  })
})
