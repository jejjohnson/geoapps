import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

const shell = (path: string) => fileURLToPath(new URL(`./packages/shell/${path}`, import.meta.url));

// In development the API runs on :8000 and Vite proxies /api to it, so the
// browser sees one origin. In compose, GEOAPPS_API_PROXY points at the api service.
// geoapps builds the shell from its source; a plug-in installs the compiled package
// and points publicDir at node_modules/@geoapps/shell/public instead.
export default defineConfig({
  plugins: [react()],
  publicDir: shell("public"),
  resolve: {
    alias: [
      { find: /^@geoapps\/shell\/styles\.css$/, replacement: shell("src/styles.css") },
      { find: /^@geoapps\/shell$/, replacement: shell("src/index.ts") },
    ],
  },
  build: {
    // MapLibre is most of the bundle; keep it in its own long-cached chunk
    rollupOptions: { output: { manualChunks: { maplibre: ["maplibre-gl"] } } },
    chunkSizeWarningLimit: 1000,
  },
  server: {
    host: true,
    port: 5173,
    proxy: { "/api": process.env.GEOAPPS_API_PROXY ?? "http://localhost:8000" },
  },
});
