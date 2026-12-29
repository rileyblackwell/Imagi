<!--
  DeployMap — how a deployed app fits together, for the home page's Deploy
  section: the frontend talks to the backend, and the backend to Postgres.

  Three cards joined by lines, in steps across a wide screen and down a phone.
  The app is Ticker Insights, the same sample project the other pictures use.
  Styles are the .fm-map rules in shared/styles/frame.css.

  It illustrates the text around it, so it is hidden from screen readers.
-->
<template>
  <div class="fm-map" aria-hidden="true">
    <template v-for="(node, index) in nodes" :key="node.name">
      <svg v-if="index" class="fm-map__link" viewBox="0 0 100 100" preserveAspectRatio="none">
        <path class="fm-map__wire fm-map__wire--across" d="M0 0C55 0 45 100 100 100" />
        <path class="fm-map__flow fm-map__wire--across" d="M0 0C55 0 45 100 100 100" pathLength="100" />
        <path class="fm-map__wire fm-map__wire--down" d="M50 0V100" />
        <path class="fm-map__flow fm-map__wire--down" d="M50 0V100" pathLength="100" />
      </svg>
      <div class="fm-panel fm-map__node">
        <svg class="fm-map__icon" viewBox="0 0 24 24"><path :d="node.icon" /></svg>
        <div>
          <b>{{ node.name }}</b>
          <span class="fm-panel__muted">{{ node.role }}</span>
        </div>
        <span class="fm-panel__ok">Online</span>
      </div>
    </template>
  </div>
</template>

<script>
import { defineComponent } from 'vue'

// A browser window, a pair of servers and a database, drawn as 24px strokes
const NODES = [
  { name: 'Frontend', role: 'Ticker Insights', icon: 'M5 4h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM3 9h18M6.5 6.5h.01M9.5 6.5h.01' },
  { name: 'Backend', role: 'Ticker Insights', icon: 'M5 4h14a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2zM5 13h14a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2zM7 7.5h.01M7 16.5h.01' },
  { name: 'Postgres', role: 'Database', icon: 'M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3' }
]

export default defineComponent({
  name: 'DeployMap',
  setup: () => ({ nodes: NODES })
})
</script>
