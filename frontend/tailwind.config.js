/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      colors: {
        bg: {
          main: "#090D16",
          sidebar: "#0D111C",
          card: "#111827",
          secondary: "#151D2B",
          elevated: "#1B2433",
        },
        border: {
          subtle: "#283344",
        },
        accent: {
          cyan: "#22D3EE",
          blue: "#3B82F6",
          purple: "#8B5CF6",
          pink: "#F472B6",
          orange: "#FB923C",
          yellow: "#FACC15",
          lime: "#A3E635",
          green: "#34D399",
          error: "#FB7185",
        },
      },
      borderRadius: {
        card: "18px",
      },
    },
  },
  plugins: [],
};
