/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Nautical Blues: #00072D #001C55 #0A2472 #0E6BA8 #A6E1FA, on white.
        navy: { 950: "#00072D", 900: "#001C55", 800: "#0A2472", 600: "#0E6BA8", 200: "#A6E1FA" },
        canvas: "#FFFFFF",
        surface: "#FFFFFF",
        subtle: "#F2F9FE",
        line: { DEFAULT: "#DCEAF5", strong: "#B9D3E8" },
        ink: { DEFAULT: "#00072D", muted: "#26345E", faint: "#56658A" },
        primary: { 50: "#EFF8FE", 100: "#DCF1FD", 200: "#A6E1FA", 400: "#3C93C9", 500: "#0E6BA8", 600: "#0A2472", 700: "#001C55", 800: "#00072D" },
        accent: { 50: "#EFF8FE", 100: "#DCF1FD", 200: "#A6E1FA", 400: "#3C93C9", 500: "#0E6BA8", 600: "#0A2472", 700: "#001C55" },
        warning: { 50: "#FFF7ED", 200: "#FED7AA", 600: "#EA7A0C", 800: "#9A3F05" },
        danger: { 50: "#FFF1F2", 200: "#FECDD3", 600: "#E11D48", 700: "#BE123C" },
      },
      boxShadow: {
        xs: "0 1px 2px rgb(0 7 45 / 0.05)",
        glow: "0 20px 60px -15px rgb(14 107 168 / 0.45)",
        card: "0 1px 2px rgb(0 7 45 / 0.04), 0 8px 24px -12px rgb(0 28 85 / 0.18)",
      },
      fontFamily: {
        hand: ['"Caveat"', "cursive"],
        sans: [
          '"Montserrat Variable"',
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "Helvetica Neue",
          "Arial",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};
