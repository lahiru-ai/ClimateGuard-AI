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
        /* Blue Design System Palette */
        ocean: {
          50: "#EEF7FF",
          100: "#D9EEFF",
          200: "#BCE0FF",
          300: "#8ECEFF",
          400: "#36BFFF",
          500: "#168BDE",
          600: "#0E6EB8",
          700: "#0B5694",
          800: "#10283D",
          900: "#0B1B2A",
          950: "#071421",
        },
        /* Keep forest/climate aliases mapped to blue-cyan for seamless compatibility */
        forest: {
          50: "#EEF7FF",
          100: "#D9EEFF",
          500: "#168BDE",
          600: "#0E6EB8",
          700: "#0B5694",
          800: "#16344D",
          900: "#0B1B2A",
          950: "#071421",
        },
        climate: {
          400: "#36BFFF",
          500: "#168BDE",
          600: "#0E6EB8",
        },
        skytech: {
          300: "#9BEFFF",
          400: "#65E5F5",
          500: "#36BFFF",
          600: "#168BDE",
        },
        softbg: "#F3F8FC",
        darkbg: "#071421",
        warn: "#F5B94C",
        danger: "#EF6464",
        navy: {
          950: "#071421",
          900: "#0B1B2A",
          800: "#10283D",
          700: "#16344D",
        },
        borderblue: "#203C52",
        ink: {
          primary: "#F4F9FF",
          secondary: "#9DB2C7",
        },
      },
      boxShadow: {
        card: "0 1px 3px 0 rgb(7 20 33 / 0.06), 0 1px 2px -1px rgb(7 20 33 / 0.04)",
        "card-hover":
          "0 14px 32px -8px rgb(7 20 33 / 0.18), 0 4px 12px -4px rgb(22 139 222 / 0.12)",
        "glow-blue": "0 0 28px -4px rgb(54 191 255 / 0.28)",
        "glow-cyan": "0 0 24px -4px rgb(101 229 245 / 0.25)",
      },
    },
  },
  plugins: [],
};

export default config;
