/// <reference types="vitest/config" />
import { defineConfig } from "vite";

// One ES module with Lit bundled in, written into the integration so that installing
// needs no build step. The built file is committed.
export default defineConfig({
  build: {
    lib: {
      entry: "src/ribbesteker-panel.ts",
      formats: ["es"],
      fileName: () => "ribbesteker-panel.js",
    },
    outDir: "../custom_components/ribbesteker/frontend/dist",
    emptyOutDir: true,
    target: "es2022",
    sourcemap: false,
  },
  test: {
    include: ["src/**/*.test.ts"],
  },
});
