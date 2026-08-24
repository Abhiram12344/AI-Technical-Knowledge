/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        "primary": "#4648d4",
        "primary-container": "#6063ee",
        "on-primary": "#ffffff",
        "on-primary-container": "#fffbff",
        "primary-fixed": "#e1e0ff",
        "primary-fixed-dim": "#c0c1ff",
        "on-primary-fixed": "#07006c",
        "on-primary-fixed-variant": "#2f2ebe",

        "secondary": "#555f6d",
        "secondary-container": "#d6e0f1",
        "on-secondary": "#ffffff",
        "on-secondary-container": "#596372",
        "secondary-fixed": "#d9e3f4",
        "secondary-fixed-dim": "#bdc7d8",
        "on-secondary-fixed": "#121c28",
        "on-secondary-fixed-variant": "#3e4755",

        "tertiary": "#555c67",
        "tertiary-container": "#6e7580",
        "on-tertiary": "#ffffff",
        "on-tertiary-container": "#fdfcff",
        "tertiary-fixed": "#dce3f0",
        "tertiary-fixed-dim": "#c0c7d3",

        "surface": "#f9f9ff",
        "surface-bright": "#f9f9ff",
        "surface-dim": "#d3daef",
        "surface-container-lowest": "#ffffff",
        "surface-container-low": "#f1f3ff",
        "surface-container": "#e9edff",
        "surface-container-high": "#e1e8fd",
        "surface-container-highest": "#dce2f7",
        "surface-variant": "#dce2f7",
        "surface-tint": "#494bd6",

        "background": "#f9f9ff",
        "on-background": "#141b2b",
        "on-surface": "#141b2b",
        "on-surface-variant": "#464554",

        "inverse-surface": "#293040",
        "inverse-on-surface": "#edf0ff",
        "inverse-primary": "#c0c1ff",

        "outline": "#767586",
        "outline-variant": "#c7c4d7",

        "error": "#ba1a1a",
        "on-error": "#ffffff",
        "error-container": "#ffdad6",
        "on-error-container": "#93000a",

        "success": "#10b981",
      },
      borderRadius: {
        "DEFAULT": "0.25rem",
        "sm": "0.125rem",
        "md": "0.375rem",
        "lg": "0.5rem",
        "xl": "0.75rem",
        "2xl": "1rem",
        "full": "9999px"
      },
      spacing: {
        "sidebar_width": "240px",
        "container_max_width": "1280px",
        "gutter": "24px",
        "margin_mobile": "16px",
        "stack_sm": "8px",
        "stack_md": "16px",
        "stack_lg": "32px"
      },
      fontFamily: {
        "headline-lg": ["Geist", "Inter", "sans-serif"],
        "headline-md": ["Geist", "Inter", "sans-serif"],
        "display-lg": ["Geist", "Inter", "sans-serif"],
        "body-lg": ["Inter", "sans-serif"],
        "body-md": ["Inter", "sans-serif"],
        "body-sm": ["Inter", "sans-serif"],
        "technical-md": ["JetBrains Mono", "monospace"],
        "technical-sm": ["JetBrains Mono", "monospace"],
        "label-caps": ["Inter", "sans-serif"]
      }
    },
  },
  plugins: [],
}
