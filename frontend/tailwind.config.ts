import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "-apple-system", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        forest: {
          50: "#eef7f4",
          100: "#d5ece4",
          500: "#2E9D70",
          600: "#23805a",
          700: "#1a6146",
          800: "#174b3f",
          900: "#123C32",
          950: "#0b2620",
        },
        climate: {
          400: "#43b888",
          500: "#2E9D70",
          600: "#23805a",
        },
        skytech: {
          400: "#6ec7f0",
          500: "#55B9E8",
          600: "#359bcb",
        },
        softbg: "#F5F9F7",
        darkbg: "#101D25",
        warn: "#F4A340",
        danger: "#E45B5B",
        navy: {
          950: "#0b151c",
          900: "#101D25",
          800: "#172731",
          700: "#223642",
        },
      },
      boxShadow: {
        card: "0 1px 3px 0 rgb(18 60 50 / 0.06), 0 1px 2px -1px rgb(18 60 50 / 0.05)",
        "card-hover":
          "0 10px 25px -5px rgb(18 60 50 / 0.10), 0 4px 10px -6px rgb(18 60 50 / 0.06)",
      },
    },
  },
  plugins: [],
};

export default config;
