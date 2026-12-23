/** @type {import('tailwindcss').Config} */
// Colours come from the БППЗ / ТППЕ emblem; the page background is photocopy-paper grey.
// Greys, paper, surface, rule and ink are CSS variables (frontend/app.css) so the dark theme can swap them;
// the emblem colours (garnet, gold) stay the same in both themes.
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;
const slate = Object.fromEntries([50, 100, 200, 300, 400, 500, 600, 700, 800, 900].map((n) => [n, v(`slate-${n}`)]));
module.exports = {
  darkMode: ["selector", '[data-theme="dark"]'],
  // Python files too: form widgets set classes such as "input input-cell" and "w-40".
  // Classes whose names are built in templates (pill-{{ vid }}, s{{ shift }}).
  safelist: ["pill-day", "pill-night", "pill-go", "pill-b", "pill-po", "s1", "s2", "s3", "s4", "c-go", "c-b", "c-po", "c-free"],
  content: ["./templates/**/*.html", "./*/templates/**/*.html", "./*/*.py", "./*/templatetags/*.py", "./static/js/*.js"],
  theme: {
    extend: {
      colors: {
        garnet: {
          50: "#fbf3f3", 100: "#f5e1e2", 200: "#e9c2c4", 300: "#d79599", 400: "#bd5d63",
          500: "#a3383f", 600: "#8c2930", 700: "#7a1e24", 800: "#5c151a", 900: "#42100f",
        },
        gold: { 300: "#f3d27f", 400: "#ecc25a", 500: "#e7b53c", 600: "#c99620" },
        slate,
        paper: v("paper"),
        surface: v("surface"),
        rule: v("rule"),
        ink: v("ink"),
      },
      fontFamily: {
        sans: ['"Fira Sans"', "system-ui", "Segoe UI", "Arial", "sans-serif"],
        cond: ['"Fira Sans Condensed"', '"Fira Sans"', "Arial Narrow", "sans-serif"],
      },
      fontSize: {
        // 14 / 16 / 17 / 19 / 23 / 32: large enough to read without leaning in
        xs: ["0.875rem", { lineHeight: "1.25rem" }],
        sm: ["1rem", { lineHeight: "1.45rem" }],
        base: ["1.0625rem", { lineHeight: "1.6rem" }],
        lg: ["1.1875rem", { lineHeight: "1.65rem" }],
        xl: ["1.4375rem", { lineHeight: "1.85rem" }],
        "2xl": ["2rem", { lineHeight: "2.3rem" }],
        "3xl": ["2.25rem", { lineHeight: "2.5rem" }],
      },
    },
  },
  plugins: [],
};
