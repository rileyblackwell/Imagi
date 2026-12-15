import { describe, it, expect } from 'vitest'
import { parse } from 'vue/compiler-sfc'
// The view's own source: mounting the workspace needs its stores, router and
// services, and what this checks is the markup the page is rooted in.
import source from '../Workspace.vue?raw'

/** The classes on the workspace's root element, as written in its template. */
function rootClasses(): string[] {
  const { descriptor, errors } = parse(source)
  expect(errors).toHaveLength(0)
  const ast = descriptor.template?.ast
  const root = ast?.children.find((node) => node.type === 1) as
    | { tag: string; props: Array<{ type: number; name: string; value?: { content: string } }> }
    | undefined
  expect(root?.tag).toBe('div')
  const cls = root?.props.find((p) => p.type === 6 && p.name === 'class')
  return (cls?.value?.content ?? '').split(/\s+/).filter(Boolean)
}

describe('Workspace (Frame)', () => {
  it('roots the page in the shared Frame theme', () => {
    const classes = rootClasses()
    expect(classes).toContain('spotlight')
    expect(classes).toContain('frame-page')
  })

  it('carries the workspace layer of the theme on the same root', () => {
    expect(rootClasses()).toContain('iw-frame')
  })
})
