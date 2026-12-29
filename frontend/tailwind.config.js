/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    screens: { sm: "600px", md: "768px", lg: "1024px", xl: "1280px" },
    extend: {
      fontFamily: {
        sans: ['"Manrope Variable"', "Manrope", "system-ui", "-apple-system", '"Segoe UI"', "sans-serif"],
      },
      transitionTimingFunction: {
        out: "var(--ease-out)",
        "in-out": "var(--ease-in-out)",
      },
    },
  },
  plugins: [],
};
