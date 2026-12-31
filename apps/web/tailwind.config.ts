import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      colors: {
        ink: {
          100: "#15211d",
          200: "#24312c",
          300: "#3d4c46",
          400: "#53635d",
          500: "#66756f",
          600: "#8b9993",
          700: "#c3cec9",
          800: "#dfe6e2",
          900: "#f0f4f2",
          950: "#fbfcfb",
        },
        accent: {
          DEFAULT: "#0f766e",
          300: "#115e59",
          400: "#0f766e",
          500: "#14b8a6",
          600: "#134e4a",
        },
      },
      boxShadow: {
        glow: "0 0 0 3px rgba(15, 118, 110, 0.14)",
      },
      keyframes: {
        "pulse-glow": {
          "0%, 100%": { opacity: "1", boxShadow: "0 0 0 0 rgba(15,118,110,0.45)" },
          "50%": { opacity: "0.85", boxShadow: "0 0 0 6px rgba(15,118,110,0)" },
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
