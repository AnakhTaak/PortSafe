import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        ws: true,
      },
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes("/node_modules/recharts/")) {
            return "recharts-core";
          }
          if (
            id.includes("/node_modules/victory-vendor/")
            || /\/node_modules\/d3-[^/]+\//.test(id)
          ) {
            return "chart-math";
          }
          if (id.includes("/node_modules/maplibre-gl/")) {
            return "maplibre";
          }
        },
      },
    },
  },
});
