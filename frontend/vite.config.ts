import { defineConfig } from "vitest/config";

const backend = "http://localhost:8000";

export default defineConfig({
  server: {
    // Same origin as in production, so the session cookie works the same way.
    proxy: {
      "/auth": backend,
      "/users": backend,
      "/projects": backend,
      "/docs": backend,
      "/openapi.json": backend,
    },
  },
  test: { environment: "jsdom", setupFiles: "tests/setup.ts", restoreMocks: true },
});
