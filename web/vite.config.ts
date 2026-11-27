/**
 * Build, development server and test settings of the web app.
 *
 * The development server forwards `/api` to the API server on this computer, so the
 * app calls the same origin in development and once built and served by the API.
 */
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

/** Address of the API server started by `mise run api`. */
const API_SERVER = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    strictPort: true,
    proxy: { "/api": API_SERVER },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    restoreMocks: true,
  },
});
