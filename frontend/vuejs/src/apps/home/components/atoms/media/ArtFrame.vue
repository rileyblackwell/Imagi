<!--
  ArtFrame — the home page's painted frame (the Frame look, shared/styles/frame.css).

  A large rounded panel of soft colour that holds either one real screenshot
  or a few product panels (the default slot), with an optional caption below.
  Its lower edge is lit like the nav bar's (shared/styles/lit-edge.css).
  Each frame takes one palette (tone), which has a light and a dark version.
-->
<template>
  <figure class="fm-figure">
    <div class="fm-art lit-box" :class="[`fm-art--${tone}`, { 'fm-art--narrow': narrow }]">
      <img
        v-if="src"
        :src="src"
        :alt="alt"
        :width="width"
        :height="height"
        :loading="eager ? 'eager' : 'lazy'"
        :fetchpriority="eager ? 'high' : 'auto'"
        decoding="async"
      />
      <slot v-else />
    </div>
    <figcaption v-if="caption" class="fm-caption">{{ caption }}</figcaption>
  </figure>
</template>

<script>
import { defineComponent } from 'vue'

export default defineComponent({
  name: 'ArtFrame',
  props: {
    tone: { type: String, default: 'dawn', validator: (v) => ['dawn', 'sky', 'peach', 'lilac'].includes(v) },
    src: { type: String, default: '' },
    alt: { type: String, default: '' },
    width: { type: [Number, String], default: undefined },
    height: { type: [Number, String], default: undefined },
    caption: { type: String, default: '' },
    // Holds a screenshot to 1000px inside the frame, so more colour shows
    narrow: { type: Boolean, default: false },
    // Above-the-fold shots should not be lazy
    eager: { type: Boolean, default: false }
  }
})
</script>
