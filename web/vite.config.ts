import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  publicDir: false,
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8765",
      "/tiles": "http://127.0.0.1:8765",
      "/icons": "http://127.0.0.1:8765",
      "/exports": "http://127.0.0.1:8765",
    },
  },
  build: { outDir: "dist", chunkSizeWarningLimit: 1500 },
});
