import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      screens: { wide: "1880px" },
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      colors: {
        ink: {
          100: "#0f1b3a",
          200: "#1d2a4d",
          300: "#33416a",
          400: "#46547a",
          500: "#55627f",
          600: "#626e8a",
          700: "#b4c0d6",
          800: "#d3dcea",
          900: "#e3eaf4",
          950: "#eef2f9",
        },
        accent: {
          DEFAULT: "#1b3a9c",
          300: "#122a78",
          400: "#1b3a9c",
          500: "#4a6be0",
          600: "#0e2160",
        },
        desk: {
          DEFAULT: "#16307f",
          deep: "#0f2260",
          line: "#3a56ad",
          soft: "#c6d3f7",
        },
        brass: "#d9b36a",
        fob: {
          1: "#ffc533",
          2: "#7cc7ff",
          3: "#ff7d5c",
          4: "#55d6a5",
        },
      },
      boxShadow: {
        glow: "0 0 0 3px rgba(27, 58, 156, 0.16)",
      },
      keyframes: {
        "pulse-glow": {
          "0%, 100%": { opacity: "1", boxShadow: "0 0 0 0 rgba(27,58,156,0.45)" },
          "50%": { opacity: "0.85", boxShadow: "0 0 0 6px rgba(27,58,156,0)" },
        },
      },
      animation: {
        "pulse-glow": "pulse-glow 1.8s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
