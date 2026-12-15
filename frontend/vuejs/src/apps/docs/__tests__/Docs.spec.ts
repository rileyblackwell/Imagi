import { describe, it, expect } from 'vitest'
import { mount, RouterLinkStub } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import DocsLayout from '../layouts/DocsLayout.vue'
import DocsIntroduction from '../views/DocsIntroduction.vue'
import DocsBuildingWithAI from '../views/DocsBuildingWithAI.vue'
import DocsModels from '../views/DocsModels.vue'
import DocsPlansAndUsage from '../views/DocsPlansAndUsage.vue'

// The shared shell is tested on its own; here it only needs to render the
// docs' slots, with the class the docs put on its root.
const DashboardLayout = {
  template: `<div class="shell">
    <aside><slot name="sidebar-header" /><slot name="sidebar-content" :setSidebarCollapsed="() => {}" /></aside>
    <slot />
  </div>`
}

describe('DocsLayout (Frame)', () => {
  const mountAt = async (path: string) => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: ['/docs', '/docs/building', '/docs/models', '/docs/plans'].map((p) => ({ path: p, component: { template: '<div />' } }))
    })
    router.push(path)
    await router.isReady()
    return mount(DocsLayout, {
      slots: { default: '<p class="page">Page</p>' },
      global: { plugins: [router], stubs: { DashboardLayout } }
    })
  }

  it('is a Frame page and follows the site theme', async () => {
    const root = (await mountAt('/docs')).element as HTMLElement
    for (const cls of ['spotlight', 'frame-page', 'docs-frame']) {
      expect(root.classList.contains(cls)).toBe(true)
    }
    expect(root.classList.contains('dark')).toBe(false)
  })

  it('titles the sidebar in quiet sentence case, with no light or pip', async () => {
    const w = await mountAt('/docs')
    const title = w.find('.docs-nav__title')
    expect(title.text()).toBe('Documentation')
    expect(title.classes().join(' ')).not.toMatch(/uppercase|tracking/)
    expect(w.html()).not.toMatch(/sl-grad|sl-coral|radial-gradient/)
  })

  it('marks only the current page, and keeps every link', async () => {
    const w = await mountAt('/docs/models')
    const links = w.findAll('nav[aria-label="Documentation"] a')
    expect(links.map((l) => l.text())).toEqual(['Welcome', 'Building with AI', 'Models & Reasoning', 'Plans & Usage'])
    const current = links.filter((l) => l.attributes('aria-current') === 'page')
    expect(current.map((l) => l.text())).toEqual(['Models & Reasoning'])
    expect(w.find('.page').exists()).toBe(true)
  })
})

describe.each([
  ['Welcome', DocsIntroduction, 'Welcome to Imagi', 'Documentation'],
  ['Building with AI', DocsBuildingWithAI, 'Building with AI', 'Build'],
  ['Models & Reasoning', DocsModels, 'Models & Reasoning', 'Models'],
  ['Plans & Usage', DocsPlansAndUsage, 'Plans & Usage', 'Pricing']
])('%s page (Frame)', (_name, page, title, label) => {
  const wrapper = () =>
    mount(page, {
      global: {
        stubs: {
          DocsLayout: { template: '<div class="layout"><slot /></div>' },
          RouterLink: RouterLinkStub
        }
      }
    })

  it('opens on a quiet label, its title and a lede', () => {
    const w = wrapper()
    expect(w.find('.docs-page .docs-header h1').text()).toBe(title)
    expect(w.find('.docs-header .sl-eyebrow').text()).toBe(label)
    expect(w.find('.sl-pill').exists()).toBe(false)
  })

  it('splits its sections with hairlines, each under a Frame heading', () => {
    const w = wrapper()
    expect(w.findAll('.docs-section').length).toBeGreaterThan(2)
    expect(w.findAll('.docs-section h2').every((h) => h.classes('docs-h2'))).toBe(true)
  })

  it('drops the old editorial pieces, coral and uppercase labels', () => {
    const html = wrapper().html()
    for (const gone of ['rule-cols', 'checklist__tick', 'callout', 'display--section', 'sl-coral', 'uppercase', 'font-display']) {
      expect(html).not.toContain(gone)
    }
  })

  it('draws its cards as Frame panels', () => {
    const w = wrapper()
    const cards = w.findAll('.docs-card')
    expect(cards.length).toBeGreaterThan(1)
    expect(cards.every((c) => c.element.closest('.docs-cards'))).toBe(true)
  })
})

describe('Docs details', () => {
  const stubs = { DocsLayout: { template: '<div><slot /></div>' }, RouterLink: RouterLinkStub }

  it('shows each model’s speed beside its name, in sentence case', () => {
    const w = mount(DocsModels, { global: { stubs } })
    const opus = w.findAll('.docs-card').find((c) => c.find('.docs-card__title').text() === 'Opus 5.5')
    expect(opus?.find('.docs-card__meta').text()).toBe('Balanced · default')
  })

  it('lists each plan’s inclusions as rows', () => {
    const w = mount(DocsPlansAndUsage, { global: { stubs } })
    const free = w.findAll('.docs-card').find((c) => c.find('.docs-card__title').text() === 'Free — $0')
    expect(free?.findAll('.docs-card__rows > li').map((li) => li.text())).toContain('Unlimited projects')
  })

  it('keeps the step to create an app, linking to the projects page where new apps start', () => {
    const w = mount(DocsBuildingWithAI, { global: { stubs } })
    const link = w.findAllComponents(RouterLinkStub).find((l) => l.props('to') === '/imagi/projects')
    expect(link?.text()).toBe('Go to your projects')
    expect(link?.classes()).toContain('docs-btn')
  })
})
