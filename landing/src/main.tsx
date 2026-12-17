import React from "react";
import { createRoot, hydrateRoot } from "react-dom/client";
import { App } from "./App";
const root = document.getElementById("root")!;
const app = <App guide={location.pathname.startsWith("/how-it-works")} />;
if (root.hasChildNodes()) hydrateRoot(root, app);
else createRoot(root).render(app);
