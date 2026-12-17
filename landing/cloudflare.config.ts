import { bindings, defineConfig } from "cf/config";

export default defineConfig({
  worker: {
    name: "hauspulse-landing",
    compatibilityDate: "2026-12-17",
    workersDev: true,
    entrypoint: "./film-worker.mjs",
    assets: { runWorkerFirst: ["/hauspulse.mp4"] },
    env: { ASSETS: bindings.assets() },
  },
});
