import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// In development the page runs on :5173 and Vite forwards API calls to FastAPI on :8000,
// so the browser sees one origin and the backend needs no CORS. In production FastAPI serves dist/.
const api = { target: "http://localhost:8000", changeOrigin: false };

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { "/v1": api, "/readyz": api } },
  // assetsInlineLimit 0: small fonts become files, not data: URIs, so the CSP can stay "self" only.
  build: { outDir: "dist", sourcemap: false, assetsInlineLimit: 0 },
});
