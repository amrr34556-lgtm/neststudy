import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "var(--sn-bg)",
        surface: {
          DEFAULT: "var(--sn-surface)",
          subtle: "var(--sn-surface-subtle)",
        },
        foreground: "var(--sn-fg)",
        muted: "var(--sn-muted)",
        border: "var(--sn-border)",
        primary: {
          DEFAULT: "var(--sn-primary)",
          hover: "var(--sn-primary-hover)",
          foreground: "var(--sn-on-primary)",
        },
        selected: "var(--sn-selected)",
        brand: {
          deep: "var(--sn-deep-brand)",
          "on-deep": "var(--sn-on-deep-brand)",
        },
        ring: "var(--sn-ring)",
        status: {
          "success-bg": "var(--sn-success-bg)",
          "success-fg": "var(--sn-success-fg)",
          "success-border": "var(--sn-success-border)",
          "warning-bg": "var(--sn-warning-bg)",
          "warning-fg": "var(--sn-warning-fg)",
          "warning-border": "var(--sn-warning-border)",
          "error-bg": "var(--sn-error-bg)",
          "error-fg": "var(--sn-error-fg)",
          "error-border": "var(--sn-error-border)",
          "info-bg": "var(--sn-info-bg)",
          "info-fg": "var(--sn-info-fg)",
          "info-border": "var(--sn-info-border)",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        display: ["var(--font-manrope)", "var(--font-inter)", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
