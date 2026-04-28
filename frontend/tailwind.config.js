/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#f0f4ff",
          100: "#dbe4fe",
          200: "#bfcffc",
          300: "#93aef8",
          400: "#6b8af3",
          500: "#4a6aeb",
          600: "#3549df",
          700: "#2d39cc",
          800: "#2a31a5",
          900: "#282f82",
          950: "#1a1e4f",
        },
        gold: {
          50: "#fffbeb",
          100: "#fef3c7",
          200: "#fde68a",
          300: "#fcd34d",
          400: "#fbbf24",
          500: "#f59e0b",
          600: "#d97706",
          700: "#b45309",
          800: "#92400e",
          900: "#78350f",
        },
        maturity: {
          1: "#ef4444",
          2: "#f97316",
          3: "#eab308",
          4: "#22c55e",
          5: "#3b82f6",
        },
      },
      fontFamily: {
        display: ["DM Serif Display", "Georgia", "serif"],
        body: ["DM Sans", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "monospace"],
      },
    },
  },
  plugins: [],
};
