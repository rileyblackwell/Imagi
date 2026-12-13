/**
 * businessTools.ts - Configuration for the modules on a project's hub page.
 *
 * Imagi lets users build a web app with AI agents. Build is the one module
 * today; more tools can be added here later. This file is the single source of
 * truth for the modules shown on a project's hub page.
 *
 * To add or change a workspace tool, edit the `businessTools` array below. The
 * hub cards, the coming-soon template pages, and routing all read from here.
 *
 * This file is domain configuration — names, taglines, icons, routes. The class
 * strings that dress a tool's accent live in `@/shared/styles/accents`, where
 * each workspace reads the same definition its hub card does.
 */

import { type ToolAccent } from '@/shared/styles'

export type { ToolAccent }
export type ToolStatus = 'available' | 'coming-soon'

/** A single capability listed on a tool category's page. */
export interface ToolFeature {
  /** Font Awesome icon class, e.g. "fa-cart-shopping". */
  icon: string
  name: string
  description: string
}

/** A workspace category shown on the project hub. */
export interface BusinessTool {
  /** Stable identifier. */
  id: string
  /**
   * URL segment used for coming-soon tools, e.g. /project/:name/sales.
   * `null` for tools that route to a dedicated view instead (e.g. Build).
   */
  slug: string | null
  /** Short label, e.g. "Build". */
  name: string
  /** One-line summary shown under the name. */
  tagline: string
  /** Longer description shown on the tool's own page. */
  description: string
  /** Font Awesome icon class, e.g. "fa-wand-magic-sparkles". */
  icon: string
  /**
   * The thin-stroke mark the hub draws, keyed to shared LineIcon's set, so the
   * hub and the home page describe a module with the same mark.
   */
  lineIcon: string
  accent: ToolAccent
  status: ToolStatus
  /** Works today but still in development; shown as a Beta pill. */
  beta?: boolean
  /**
   * Named route to navigate to when the card is clicked. Available tools point
   * at a real view. There are none today; old tool links forward to the project's workspace.
   */
  routeName: string
  /** Planned capabilities, rendered as a preview on the tool's page. */
  features: ToolFeature[]
}

/**
 * The modules of the Imagi workspace. Today that is "Build", the AI app builder.
 */
export const businessTools: BusinessTool[] = [
  {
    id: 'build',
    slug: null,
    name: 'Build',
    tagline: 'Create your app with AI',
    description:
      'Design and build your web application with AI agents. Describe what you want in plain language and Imagi generates the pages, styling, and logic for your app.',
    icon: 'fa-wand-magic-sparkles',
    lineIcon: 'design',
    accent: 'blue',
    status: 'available',
    routeName: 'builder-workspace',
    features: [
      { icon: 'fa-comments', name: 'AI agents', description: 'Chat with agents that build and edit your app.' },
      { icon: 'fa-code', name: 'Live workspace', description: 'Generate and refine pages in real time.' },
      { icon: 'fa-eye', name: 'Instant preview', description: 'See your app update as you build.' },
    ],
  },
]

/** Look up a tool by its URL slug (for coming-soon routes). */
export function getToolBySlug(slug: string): BusinessTool | undefined {
  return businessTools.find(tool => tool.slug === slug)
}
