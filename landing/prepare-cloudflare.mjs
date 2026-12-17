import { cp, mkdir, rm, writeFile } from "node:fs/promises";
import { basename } from "node:path";
import config from "./cloudflare.config.ts";

const output = ".cloudflare/output/v1";
const worker = `${output}/workers/default`;
const { entrypoint, ...settings } = config.worker;
const mainModule = basename(entrypoint);

await rm(output, { recursive: true, force: true });
await mkdir(`${worker}/bundle`, { recursive: true });
await Promise.all([
  cp("dist", `${worker}/assets`, { recursive: true }),
  cp(entrypoint, `${worker}/bundle/${mainModule}`),
  writeFile(`${output}/config.json`, JSON.stringify({ buildContext: { isPreview: false } })),
  writeFile(`${worker}/worker.config.json`, JSON.stringify({
    ...settings,
    manifest: { type: "partial", mainModule, modules: {} },
  })),
]);
