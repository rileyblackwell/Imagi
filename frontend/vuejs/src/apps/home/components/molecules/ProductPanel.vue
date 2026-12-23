<!--
  ProductPanel — a small piece of the real app, drawn in HTML, that the home
  page uses in place of icons (the Frame look, shared/styles/frame.css).

  The labels come from the app itself (Your AI accounts, Connected, Coming
  soon, Needs your answer, Deploy). The app name, question and web address are
  a sample project, Ticker Insights, the same one the screenshots show. The
  two close-ups crop the real workspace screenshot.

  Panels illustrate the text beside them, so they are hidden from screen
  readers, like a decorative picture. Each panel's lower edge is lit like the
  nav bar's (shared/styles/lit-edge.css).
-->
<template>
  <div v-if="kind === 'threads'" class="fm-crop fm-crop--threads" aria-hidden="true">
    <img src="/product/workspace-chat.webp" alt="" width="2400" height="1500" loading="lazy" decoding="async" />
  </div>

  <div v-else-if="kind === 'browser'" class="fm-crop fm-crop--browser" aria-hidden="true">
    <img src="/product/workspace-chat.webp" alt="" width="2400" height="1500" loading="lazy" decoding="async" />
    <svg class="fm-crop__pointer" viewBox="0 0 20 24">
      <path d="M2 1.5v18.5l5-4.6 3.4 7 3.1-1.5-3.3-6.8H17z" fill="#fff" stroke="#000" stroke-width="1.4" stroke-linejoin="round" />
    </svg>
  </div>

  <div v-else-if="kind === 'services'" class="fm-panel fm-panel--services lit-box" aria-hidden="true">
    <div class="fm-panel__service"><b>ticker-insights</b><span class="fm-panel__ok">Online</span></div>
    <i class="fm-panel__link"></i>
    <div class="fm-panel__service"><b>Postgres</b><span class="fm-panel__ok">Online</span></div>
  </div>

  <div v-else class="fm-panel lit-box" :class="`fm-panel--${kind}`" aria-hidden="true">
    <template v-if="kind === 'ai'">
      <p class="fm-panel__title">Your AI accounts</p>
      <div class="fm-panel__row"><b>ChatGPT</b><span class="fm-panel__ok">Connected</span></div>
      <div class="fm-panel__row"><b>Gemini</b><span class="fm-panel__muted">Coming soon</span></div>
    </template>

    <template v-else-if="kind === 'deploy'">
      <div class="fm-panel__row"><b>Ticker Insights</b><span class="fm-panel__btn">Deploy</span></div>
      <div class="fm-panel__url"><span class="fm-panel__ok"></span>ticker-insights.up.railway.app</div>
    </template>

    <template v-else-if="kind === 'repo'">
      <p class="fm-panel__title">imagi</p>
      <ul class="fm-panel__files">
        <li>backend/</li>
        <li>docs/</li>
        <li>frontend/</li>
        <li>railway/</li>
        <li>LICENSE<span class="fm-panel__muted">MIT License</span></li>
      </ul>
    </template>

    <template v-else-if="kind === 'ask'">
      <div class="fm-panel__who">
        <span class="fm-panel__avatar">i</span><b>Coordinator</b><span class="fm-panel__ask">Needs your answer</span>
      </div>
      <p class="fm-panel__question">Should the Pro plan be $9 a month?</p>
      <div class="fm-panel__buttons">
        <span class="fm-panel__btn">Yes</span><span class="fm-panel__btn fm-panel__btn--quiet">Change it</span>
      </div>
    </template>

    <template v-else-if="kind === 'costs'">
      <div class="fm-panel__row"><span class="fm-panel__muted">Building</span><b>Free</b></div>
      <div class="fm-panel__row"><span class="fm-panel__muted">Connecting your AI</span><b>Free</b></div>
      <div class="fm-panel__row"><span class="fm-panel__muted">Your app online</span><b>Monthly plan</b></div>
    </template>
  </div>
</template>

<script>
import { defineComponent } from 'vue'

export const PANEL_KINDS = ['ai', 'deploy', 'repo', 'ask', 'threads', 'browser', 'services', 'costs']

export default defineComponent({
  name: 'ProductPanel',
  props: {
    kind: { type: String, required: true, validator: (v) => PANEL_KINDS.includes(v) }
  }
})
</script>
