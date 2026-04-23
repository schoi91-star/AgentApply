/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#f5f7ff",
          500: "#4f46e5",
          600: "#4338ca",
          700: "#3730a3",
        },
      },
      // Plain `border` without a color suffix should render as slate-700 to
      // blend with the dark theme; prevents faint gray-200 lines on dark bg.
      borderColor: {
        DEFAULT: "rgb(51 65 85)",
      },
    },
  },
  plugins: [],
};
