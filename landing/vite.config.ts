import { defineConfig } from "vite";
export default defineConfig({
  build: {
    rollupOptions: { input: ["index.html", "how-it-works/index.html"] },
  },
});
