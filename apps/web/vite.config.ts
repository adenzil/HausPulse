import { defineConfig } from "vite";

export default defineConfig({
  server: { strictPort: true, proxy: { "/api": "http://127.0.0.1:8000" } },
  build: {
    rollupOptions: {
      onwarn(warning, warn) {
        if (warning.code === "MODULE_LEVEL_DIRECTIVE") return;
        warn(warning);
      },
    },
  },
});
