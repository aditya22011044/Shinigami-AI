/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["class"],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        display: ["Cinzel", "Georgia", "serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
      colors: {
        bg: {
          main: "#08080A",
          sidebar: "#0C0C0F",
          card: "#121317",
          secondary: "#17181E",
          elevated: "#1E2028",
        },
        border: {
          subtle: "#23252F",
        },
        accent: {
          gold: "#F5B81C",
          cyan: "#22D3EE",
          blue: "#3B82F6",
          purple: "#8B5CF6",
          pink: "#F472B6",
          orange: "#FB923C",
          yellow: "#FACC15",
          lime: "#A3E635",
          green: "#34D399",
          error: "#EF4444",
        },
      },
      borderRadius: {
        card: "18px",
      },
    },
  },
  plugins: [],
};
