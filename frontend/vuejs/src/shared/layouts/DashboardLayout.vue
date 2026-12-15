<!-- Global authenticated app shell: one sidebar engine for every workspace
     (docs, builder, …). The sidebar's surface, motion, collapse behaviour and
     the top-bar toggle are shared here; each section customises width and the
     panel's contents through props + slots.

     Collapsed means GONE: the panel slides fully off-canvas on every
     breakpoint and the content reclaims the full width. The only control that
     brings it back lives in the top bar (SidebarToggle), never inside the
     panel — so it can never disappear along with the thing it opens. -->
<template>
  <BaseLayout :app-shell="appShell">
    <a
      v-if="!appShell"
      href="#main-content"
      class="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[100] focus:px-4 focus:py-2 focus:rounded-full focus:bg-paper-raised focus:text-ink dark:focus:text-bone focus:shadow-lg focus:text-sm focus:font-semibold"
    >Skip to main content</a>
    <!-- App-shell views (the builder workspace) fill the shell exactly and clip
         overflow, so nothing below can push the page taller than the viewport.
         BaseLayout takes the shell out of flow on top of this, which is what
         actually guarantees the document can never scroll — see the comment
         there for why sizing alone is not enough. -->
    <div class="flex" :class="appShell ? 'h-full min-h-0 overflow-hidden' : 'min-h-screen'">
      <!-- Sidebar: the same glass as the navbar (bg-white/80 blur + hairline),
           so the top bar and the panel read as one continuous frame around the
           page. On mobile it drops below the navbar and becomes an off-canvas
           drawer that floats over the content.

           One coordinated glide for the whole shell: the panel slides on
           transform, the content margin and navbar offset animate in lockstep
           on the same curve (the home page's reveal easing), so nothing tears
           or lags. -->
      <aside
        class="[transition:transform_0.32s_var(--app-ease)] will-change-transform motion-reduce:[transition:none] fixed bottom-0 left-0 z-30 flex flex-col top-nav border-r border-ink/[0.08] dark:border-white/[0.08] bg-canvas/80 backdrop-blur-xl max-md:shadow-[0_24px_60px_-20px_rgba(15,23,42,0.35)] dark:max-md:shadow-[0_24px_60px_-20px_rgba(0,0,0,0.7)]"
        :class="[
          asideWidthClass,
          // An app shell's panel fills a phone's screen, so there is nothing
          // behind it to see through the glass. The blur still has to be
          // recomputed on every frame the panel's contents scroll, which on
          // iOS Safari is what made the builder's chat judder, so on a phone
          // the panel is solid instead.
          appShell && 'max-md:bg-canvas max-md:backdrop-blur-none',
          isSidebarCollapsed ? '-translate-x-full pointer-events-none' : 'translate-x-0'
        ]"
        :aria-hidden="isSidebarCollapsed ? 'true' : undefined"
      >
        <!-- Section header, when the section supplies one. App shells like the
             builder put their own header inside #sidebar-content instead. -->
        <div
          v-if="$slots['sidebar-header']"
          class="flex-shrink-0 h-14 flex items-center gap-2 px-3 border-b border-ink/[0.08] dark:border-white/[0.08]"
        >
          <div class="flex-1 min-w-0">
            <slot name="sidebar-header"></slot>
          </div>
        </div>

        <!-- Custom Sidebar Content -->
        <div class="flex-1 min-h-0 overflow-hidden">
          <slot
            name="sidebar-content"
            :isSidebarCollapsed="isSidebarCollapsed"
            :toggleSidebar="toggleSidebar"
            :setSidebarCollapsed="setSidebarCollapsed"
          ></slot>
        </div>
      </aside>

      <!-- Main content — margin animates to match the sidebar, and drops to 0
           when the panel is collapsed (or on mobile, where the panel overlays
           rather than pushes). -->
      <div
        class="[transition:margin_0.32s_var(--app-ease),left_0.32s_var(--app-ease)] motion-reduce:[transition:none] flex-1 flex flex-col ml-0"
        :class="[
          appShell ? 'h-full min-h-0 overflow-hidden' : 'min-h-screen',
          isSidebarCollapsed ? '' : contentOffsetClass
        ]"
      >
        <!-- Navbar. It anchors itself to the top of the viewport; this only
             restates the surface it wears inside the app shell. -->
        <SiteNavbar
          v-if="siteNav"
          class="z-20 bg-canvas/80 backdrop-blur-md border-b border-ink/[0.08] dark:border-white/[0.08]"
        >
          <template #left-leading>
            <SidebarToggle
              :open="!isSidebarCollapsed"
              class="mr-1 -ml-3 sm:-ml-5 lg:-ml-9"
              :class="hideToggleOnMobile ? 'max-md:hidden' : ''"
              @toggle="toggleSidebar"
            />
          </template>
        </SiteNavbar>
        <!-- The glide's curve again; `!` because the bar's own
             transition-colors would otherwise win. (The site bar above never
             took this: its root is a fragment, so the old scoped rule did not
             reach it, and it keeps the bar's own colour transition.) -->
        <BaseNavbar
          v-else
          class="z-20 bg-canvas/80 backdrop-blur-md border-b border-ink/[0.08] dark:border-white/[0.08]
                 ![transition:margin_0.32s_var(--app-ease),left_0.32s_var(--app-ease)] motion-reduce:![transition:none]"
          fluid
        >
          <!-- The permanent show/hide control, pinned to the far left of the
               top bar (before the wordmark) so collapsing the panel never
               hides the only way back. Public sections (docs) wear the site
               bar above, which pins it the same way. -->
          <template #left-leading>
            <SidebarToggle
              :open="!isSidebarCollapsed"
              class="mr-1 -ml-3 sm:-ml-5 lg:-ml-9"
              :class="hideToggleOnMobile ? 'max-md:hidden' : ''"
              @toggle="toggleSidebar"
            />
          </template>
          <!-- The far end of the bar, for a section that puts its own control
               there (the workspace's view switcher on a phone). -->
          <template v-if="$slots['bar-end']" #right>
            <slot
              name="bar-end"
              :isSidebarCollapsed="isSidebarCollapsed"
              :setSidebarCollapsed="setSidebarCollapsed"
            ></slot>
          </template>
        </BaseNavbar>

        <!-- Main content area -->
        <main
          id="main-content"
          tabindex="-1"
          class="flex-1 flex flex-col relative pt-nav bg-canvas overflow-hidden focus:outline-none"
          :class="appShell ? 'min-h-0' : ''"
        >
          <!-- setSidebarCollapsed reaches the content because the panel can be
               collapsed away entirely: whatever fills this slot may then be the
               only thing on screen, and needs its own way to bring it back. -->
          <slot
            :isSidebarCollapsed="isSidebarCollapsed"
            :setSidebarCollapsed="setSidebarCollapsed"
          ></slot>
        </main>

        <!-- Footer (hidden for full-screen app-shell views like the builder);
             BaseFooter supplies its own canvas + hairline. It sits on its own
             layer (relative z-10), as in DefaultLayout, so a section's fixed
             page floor (the docs' bg-sl-bg layer at z-0) can't paint over it. -->
        <BaseFooter v-if="!appShell" class="relative z-10" />
      </div>

      <!-- Mobile scrim: dims the content behind the drawer and taps to close.
           Desktop pushes content instead, so it's mobile-only. -->
      <transition
        enter-active-class="transition-opacity duration-200 ease-out"
        leave-active-class="transition-opacity duration-200 ease-in"
        enter-from-class="opacity-0"
        leave-to-class="opacity-0"
      >
        <div
          v-if="!isSidebarCollapsed"
          class="md:hidden fixed top-nav left-0 right-0 bottom-0 z-20 bg-ink/25 dark:bg-black/45 backdrop-blur-[1px]"
          aria-hidden="true"
          @click="setSidebarCollapsed(true)"
        ></div>
      </transition>
    </div>
  </BaseLayout>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import BaseLayout from './BaseLayout.vue'
import { BaseNavbar, BaseFooter, SiteNavbar } from '@/shared/components'
// Not a public atom: this layout is its only consumer.
import SidebarToggle from '@/shared/components/atoms/buttons/SidebarToggle.vue'

const props = withDefaults(defineProps<{
  storageKey?: string
  // When true, this is a full-screen app shell (e.g. the builder workspace):
  // the site footer is dropped so the content fills the viewport exactly.
  appShell?: boolean
  // Per-section sizing. Passed as ready-made utility classes so the responsive
  // (md:) variants compose cleanly and there are no scoped-style specificity
  // fights. The content offset applies only at md+ — on mobile the panel
  // overlays, so the content is never pushed.
  asideWidthClass?: string
  contentOffsetClass?: string
  // Start collapsed on small screens (no stored preference yet) so a section
  // whose panel is a menu (docs) opens to its content, not the menu.
  mobileDefaultCollapsed?: boolean
  // Sections with their own mobile view switcher (the builder) suppress the
  // top-bar toggle on mobile to avoid two competing controls.
  hideToggleOnMobile?: boolean
  // Public sections (docs) wear the site's full bar, with its links and
  // session actions; app shells keep the bare wordmark bar.
  siteNav?: boolean
}>(), {
  asideWidthClass: 'w-72',
  contentOffsetClass: 'md:ml-72',
})

// Sidebar state. Initialised synchronously (before first paint) so a
// mobile-default-collapsed section never flashes its panel open then shut.
const isSidebarCollapsed = ref(getInitialCollapsed())

function getInitialCollapsed(): boolean {
  if (typeof window === 'undefined') return false
  if (props.storageKey) {
    const saved = localStorage.getItem(props.storageKey)
    if (saved !== null) return saved === 'true'
  }
  if (props.mobileDefaultCollapsed && window.innerWidth < 768) return true
  return false
}

// Toggle sidebar collapsed state
const toggleSidebar = () => {
  setSidebarCollapsed(!isSidebarCollapsed.value)
}

// Set the sidebar collapsed state directly (used by the mobile view switcher)
const setSidebarCollapsed = (collapsed: boolean) => {
  isSidebarCollapsed.value = collapsed
  if (props.storageKey) {
    localStorage.setItem(props.storageKey, isSidebarCollapsed.value ? 'true' : 'false')
  }
}
</script>
