import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  // tsconfig keeps JSX for Next; tests that render a component to static markup need it compiled.
  oxc: { jsx: { runtime: "automatic" } },
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.{ts,tsx}"],
    // The mock API simulates network latency, so full-journey tests need headroom.
    testTimeout: 60_000,
    setupFiles: ["./src/__tests__/setup-dom.ts"],
  },
});
