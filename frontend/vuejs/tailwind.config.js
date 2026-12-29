import typography from '@tailwindcss/typography';

/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: [
    "./index.html",
    "./src/**/*.{vue,js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // The page behind everything (shared/styles/tokens.css). The
        // `<alpha-value>` placeholder lets `bg-canvas/80` compose.
        canvas: 'rgb(var(--app-canvas) / <alpha-value>)',

        // The Frame tokens (shared/styles/frame.css). Each class is named after
        // its custom property — `text-sl-muted` reads var(--sl-muted) — and is
        // theme-aware on its own, so none needs a `dark:` twin. They resolve
        // inside a `.frame` root.
        sl: Object.fromEntries(
          [
            'bg', 'bg-deep', 'surface', 'surface-2', 'line', 'line-strong',
            'chip-bg', 'chip-bg-hover', 'text', 'muted', 'faint', 'placeholder',
            'focus', 'ok', 'bad', 'wait', 'work',
          ].map((name) => [name, `var(--sl-${name})`]),
        ),

        // The workspace's translucent header (build/styles/workspace.css).
        iw: { 'material-bg': 'var(--iw-material-bg)' },
      },
      fontFamily: {
        // Instrument Sans is Imagi's one typeface (index.html loads it).
        sans: [
          'Instrument Sans',
          '-apple-system',
          'BlinkMacSystemFont',
          'Segoe UI',
          'Roboto',
          'Helvetica Neue',
          'Arial',
          'sans-serif',
        ],
        sl: 'var(--sl-font)',
      },
      spacing: {
        // The fixed top bar's height in an app shell: the flush slab's 56px plus
        // its 1px hairline. Anything that sits under the bar (the shell's
        // sidebar, main content and mobile scrim) offsets by this, so the
        // panels sit flush against it instead of leaving a dead strip.
        // Keep in sync with --nav-h in shared/styles/nav-glass.css.
        'nav': 'calc(3.5rem + 1px)',
      },
      boxShadow: {
        'sl-card': 'var(--sl-card-shadow)',
        'sl-prompt': 'var(--sl-prompt-shadow)',
        'sl-prompt-focus': 'var(--sl-prompt-shadow-focus)',
        'iw-1': 'var(--iw-shadow-1)',
        'iw-2': 'var(--iw-shadow-2)',
        'iw-3': 'var(--iw-shadow-3)',
        'iw-focus': 'var(--iw-focus-ring)',
      },
      borderRadius: {
        'iw-xs': 'var(--iw-r-xs)',
        'iw-sm': 'var(--iw-r-sm)',
        'iw-md': 'var(--iw-r-md)',
        'iw-lg': 'var(--iw-r-lg)',
      },
      // The workspace's motion vocabulary (build/styles/workspace.css) and the
      // site-wide ease (tokens.css): `duration-iw-2 ease-iw-out`.
      transitionDuration: {
        'iw-1': 'var(--iw-dur-1)',
        'iw-2': 'var(--iw-dur-2)',
        'iw-3': 'var(--iw-dur-3)',
        'iw-4': 'var(--iw-dur-4)',
      },
      transitionTimingFunction: {
        'iw-out': 'var(--iw-ease-out)',
        'iw-spring': 'var(--iw-ease-spring)',
        'iw-inout': 'var(--iw-ease-inout)',
        'iw-ambient': 'var(--iw-ease-ambient)',
        app: 'var(--app-ease)',
      },
      animation: {
        'fade-in': 'fade-in 0.5s ease-out forwards',
      },
      keyframes: {
        'fade-in': {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
      },
    },
  },
  plugins: [
    typography,
  ],
}
