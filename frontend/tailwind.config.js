/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#F6F7FB",
        navy: {
          DEFAULT: "#303E6C",
          hover: "#253158",
          soft: "#EEF1F8",
        },
        slateblue: {
          DEFAULT: "#6C7AA7",
          light: "#8F9BC0",
        },
      },
      fontFamily: {
        sans: ['"DM Sans"', "system-ui", "sans-serif"],
        display: ['"Manrope"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 3px rgba(48, 62, 108, 0.05), 0 8px 24px rgba(48, 62, 108, 0.04)",
      },
    },
  },
  plugins: [],
};
