import { describe, it, expect } from 'vitest'
import { groupActivity, HANDOFF_TOOLS } from '../activitySteps'
import { toolCallToActivityStep } from '../../services/agentService'

const step = (name: string, path?: string, extra: Record<string, string> = {}) =>
  toolCallToActivityStep(name, path ? { path, ...extra } : (Object.keys(extra).length ? extra : undefined))

const HOME = 'frontend/react/src/apps/home/views/HomeView.tsx'
const ABOUT = 'frontend/react/src/apps/home/views/AboutView.tsx'
const CONTACT = 'frontend/react/src/apps/home/views/ContactView.tsx'
const NAV = 'frontend/react/src/apps/home/components/NavBar.tsx'
const labels = (groups: ReturnType<typeof groupActivity>) => groups.map(group => group.label)

describe('groupActivity', () => {
  it('folds a run of looking and re-planning into two plain steps', () => {
    // The run Riley saw: plan, look, look at the home page, plan again, look again.
    const groups = groupActivity([
      step('update_plan'),
      step('read_file', 'frontend/react/package.json'),
      step('read_file', HOME),
      step('update_plan'),
      step('grep_files', undefined, { pattern: 'nav' }),
    ])
    expect(labels(groups)).toEqual(['Planned the work', 'Looked through your project'])
    expect(groups[1]!.count).toBe(3)
  })

  it('names the one page it only looked at', () => {
    expect(labels(groupActivity([step('read_file', HOME), step('read_file', HOME)]))).toEqual([
      'Looked at your home page',
    ])
  })

  it('names the pages it changed, and says plainly when it changed more', () => {
    expect(labels(groupActivity([step('edit_file', HOME), step('edit_file', HOME)]))).toEqual([
      'Updated your home page',
    ])
    expect(labels(groupActivity([step('edit_file', HOME), step('update_file', ABOUT)]))).toEqual([
      'Updated your home and about pages',
    ])
    expect(labels(groupActivity([step('edit_file', HOME), step('edit_file', NAV)]))).toEqual([
      'Updated your home page and other parts of your app',
    ])
    expect(labels(groupActivity([step('edit_file', NAV), step('edit_file', 'backend/django/x.py')]))).toEqual([
      'Made changes to your app',
    ])
  })

  it('says it built new pages', () => {
    expect(labels(groupActivity([
      step('create_file', HOME), step('create_file', ABOUT), step('create_file', CONTACT),
    ]))).toEqual(['Built your home, about and contact pages'])
  })

  it('keeps a single step in its own words', () => {
    expect(labels(groupActivity([step('create_file', NAV)]))).toEqual(['Added something new to your app'])
  })

  it('keeps the order of the work: change, check, change', () => {
    const groups = groupActivity([
      step('edit_file', HOME),
      step('browser', undefined, { actions: 'screenshot' }),
      step('browser', undefined, { actions: 'left_click' }),
      step('edit_file', HOME),
    ])
    expect(labels(groups)).toEqual([
      'Updated your home page',
      'Tried out your app in the preview',
      'Updated your home page',
    ])
  })

  it('folds checks of the preview and the backend into one', () => {
    expect(labels(groupActivity([
      step('check_backend'), step('browser', undefined, { actions: 'screenshot' }),
    ]))).toEqual(['Checked that your app works'])
  })

  it('leaves out what other cards already show', () => {
    expect(groupActivity([step('dispatch_task'), step('message_task')], { omit: HANDOFF_TOOLS })).toEqual([])
    expect(labels(groupActivity([step('read_file', HOME), step('dispatch_task')], { omit: HANDOFF_TOOLS }))).toEqual([
      'Looked at your home page',
    ])
  })

  it('never shows a file path', () => {
    const groups = groupActivity([step('read_file', NAV), step('edit_file', NAV), step('create_file', 'a/b/c.py')])
    for (const group of groups) expect(group.label).not.toMatch(/[/.]|tsx|py/)
  })
})
