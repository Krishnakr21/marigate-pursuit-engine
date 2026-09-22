/** @type {import('tailwindcss').Config} */

// Every colour is a CSS variable defined in src/app/globals.css.
// To re-theme the app, change the values there; no component needs editing.
const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

module.exports = {
  content: [
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: token("canvas"),
        surface: token("surface"),
        well: token("well"),
        line: { DEFAULT: token("line"), strong: token("line-strong") },
        ink: { DEFAULT: token("ink"), soft: token("ink-soft") },
        muted: token("muted"),
        faint: token("faint"),
        // The machine: agents, primary actions, navigation
        accent: { DEFAULT: token("accent"), strong: token("accent-strong") },
        "on-accent": token("on-accent"),
        // The human: anything waiting on, or done by, a person
        human: { DEFAULT: token("human"), strong: token("human-strong"), ink: token("human-ink") },
        info: token("info"),
        ok: { DEFAULT: token("ok"), strong: token("ok-strong") },
        danger: token("danger"),
        plum: token("plum"),
        rail: { DEFAULT: token("rail"), raised: token("rail-raised"), text: token("rail-text") },
      },
      fontFamily: {
        sans: ["var(--font-sans)"],
        display: ["var(--font-display)"],
        mono: ["var(--font-mono)"],
      },
    },
  },
  plugins: [],
};
