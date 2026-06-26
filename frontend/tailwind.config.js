/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        wb: {
          purple: "#cb11ab",
          dark: "#481173",
        },
      },
    },
  },
  plugins: [],
};
