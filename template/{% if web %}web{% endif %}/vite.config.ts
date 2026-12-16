import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The shell's offline basemap and favicon come from the package. In development the
// API runs on :8000 and Vite proxies /api to it; in compose, GEOAPPS_API_PROXY points
// at the api service.
export default defineConfig({
  plugins: [react()],
  publicDir: "node_modules/@geoapps/shell/public",
  build: {
    rollupOptions: { output: { manualChunks: { maplibre: ["maplibre-gl"] } } },
    chunkSizeWarningLimit: 1000,
  },
  server: {
    host: true,
    port: 5173,
    proxy: { "/api": process.env.GEOAPPS_API_PROXY ?? "http://localhost:8000" },
  },
});
