<!--
  ImagiWordmark.vue - the "Painted Dot" wordmark on its own, with no link

  A lowercase "imagi" in the Frame face (Instrument Sans, semibold), ink in
  light mode and white in dark. The last i is set dotless (ı) and given a drawn
  dot painted in the site's daylight colours (peach, lilac, gold; --day-* in
  shared/styles/tokens.css).

  The dot is placed from Instrument Sans's own metrics at line-height 1: the
  baseline sits 0.86em down the line, and the i's dot is centred 0.66em above
  it and 0.13em in from the glyph's left edge. It is 0.2em across, so its top
  is 0.097em down. Because everything is in em, the dot holds its place at any
  size, so size="inherit" can set the word inside running text such as a
  heading.

  The word is hidden from assistive tech, since the dotless glyph reads oddly;
  whatever wraps it names the brand (ImagiLogo's aria-label, or screen-reader
  text beside it in a heading).

  The ink lives here rather than in Frame's tokens because the logo also
  renders outside a Frame root.
-->
<template>
  <span
    class="wordmark font-['Instrument_Sans',ui-sans-serif,system-ui,sans-serif] font-semibold tracking-[-0.04em] whitespace-nowrap
           leading-none text-[#141414] dark:text-[#f1f1f2] transition-colors duration-300"
    :class="[
      size === 'inherit' ? 'text-[1em]' :
      size === 'sm' ? 'text-lg' :
      size === 'md' ? 'text-[1.4rem]' :
      size === 'lg' ? 'text-[1.75rem]' :
      size === 'xl' ? 'text-4xl' :
      'text-[1.4rem]'
    ]"
    aria-hidden="true"
  >imag<span class="wordmark__i wordmark__i--lit relative inline-block">ı<i
    class="wordmark__dot absolute top-[0.097em] left-[0.13em] w-[0.2em] h-[0.2em] rounded-[50%] -translate-x-1/2
           bg-[linear-gradient(135deg,var(--day-peach)_0%,var(--day-lilac)_55%,var(--day-gold)_100%)]"
  ></i></span></span>
</template>

<script setup lang="ts">
defineProps({
  /**
   * Size variant; "inherit" takes the size of the surrounding text
   */
  size: {
    type: String,
    default: 'md',
    validator: (value: string) => ['sm', 'md', 'lg', 'xl', 'inherit'].includes(value)
  }
})
</script>
