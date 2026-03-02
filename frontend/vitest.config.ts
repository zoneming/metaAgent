import { defineConfig } from "vitest/config";
import path from "node:path";

export default defineConfig({
  resolve: {
    alias: {
      "react-markdown": path.resolve(__dirname, "src/vendor/react-markdown.tsx"),
      "remark-gfm": path.resolve(__dirname, "src/vendor/remark-gfm.ts")
    }
  },
  test: {
    environment: "jsdom",
    globals: true,
    include: ["src/**/*.test.ts", "src/**/*.test.tsx"]
  }
});
