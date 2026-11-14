/** @type {import('tailwindcss').Config} */
// Colours come from the БППЗ / ТППЕ emblem; the page background is photocopy-paper grey.
module.exports = {
  // Python files too: form widgets set classes such as "input input-cell" and "w-40".
  // Classes whose names are built in templates (pill-{{ vid }}, s{{ shift }}).
  safelist: ["pill-day", "pill-night", "pill-go", "pill-b", "pill-po", "s1", "s2", "s3", "s4"],
  content: ["./templates/**/*.html", "./*/templates/**/*.html", "./*/*.py", "./*/templatetags/*.py", "./static/js/*.js"],
  theme: {
    extend: {
      colors: {
        garnet: {
          50: "#fbf3f3", 100: "#f5e1e2", 200: "#e9c2c4", 300: "#d79599", 400: "#bd5d63",
          500: "#a3383f", 600: "#8c2930", 700: "#7a1e24", 800: "#5c151a", 900: "#42100f",
        },
        gold: { 300: "#f3d27f", 400: "#ecc25a", 500: "#e7b53c", 600: "#c99620" },
        paper: "#edeef0",
        rule: "#d3d6db",
        ink: "#24262b",
      },
      fontFamily: {
        sans: ['"Fira Sans"', "system-ui", "Segoe UI", "Arial", "sans-serif"],
        cond: ['"Fira Sans Condensed"', '"Fira Sans"', "Arial Narrow", "sans-serif"],
      },
      fontSize: {
        // 13 / 15 / 17 / 21 / 28
        xs: ["0.8125rem", { lineHeight: "1.15rem" }],
        sm: ["0.875rem", { lineHeight: "1.3rem" }],
        base: ["0.9375rem", { lineHeight: "1.45rem" }],
        lg: ["1.0625rem", { lineHeight: "1.5rem" }],
        xl: ["1.3125rem", { lineHeight: "1.75rem" }],
        "2xl": ["1.75rem", { lineHeight: "2.1rem" }],
      },
    },
  },
  plugins: [],
};
