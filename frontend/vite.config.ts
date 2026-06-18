import path from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// В dev: API проксируется на локальный backend или docker-сервис.
// В prod: фронт собирается в dist/, отдаётся через Caddy, который проксирует /api.
export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
    },
  },
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: process.env.VITE_API_URL || "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
    sourcemap: false,
  },
});
