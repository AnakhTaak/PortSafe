/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ocean: "#070F1C",
        navigation: "#081521",
        panel: "#111E2E",
        border: "#223247",
        cyan: "#00D4FF",
        success: "#10B981",
        amber: "#F59E0B",
        muted: "#94A3B8",
      },
    },
  },
  plugins: [],
};
