import { readFile, writeFile } from "node:fs/promises";
import { createElement } from "react";
import { renderToString } from "react-dom/server";
import { createServer } from "vite";

const server = await createServer({
  server: { middlewareMode: true, hmr: false },
  appType: "custom",
});
try {
  const { App } = await server.ssrLoadModule("/src/App.tsx");
  for (const route of ["", "how-it-works/"]) {
    const path = "dist/" + route + "index.html";
    const template = await readFile(path, "utf8");
    const content = renderToString(
      createElement(App, { guide: Boolean(route) }),
    );
    await writeFile(
      path,
      template.replace(
        '<div id="root"></div>',
        () => '<div id="root">' + content + "</div>",
      ),
    );
  }
} finally {
  await server.close();
}
