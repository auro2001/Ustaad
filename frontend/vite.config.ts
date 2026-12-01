import { createHash } from "node:crypto";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

/** Emits dist/sw.js with the list of built files to precache (app shell for offline use). */
function ustaadPwa(): Plugin {
  const template = readFileSync(new URL("./pwa/sw.template.js", import.meta.url), "utf8");
  const publicDir = new URL("./public/", import.meta.url);
  const listPublic = (dir: string): string[] =>
    readdirSync(dir).flatMap((f) => {
      const p = join(dir, f);
      return statSync(p).isDirectory() ? listPublic(p) : [p];
    });
  return {
    name: "ustaad-pwa",
    apply: "build",
    generateBundle(_opts, bundle) {
      const built = Object.keys(bundle)
        // woff2 only: every browser that supports service workers also supports woff2
        .filter((f) => f !== "index.html" && !f.endsWith(".map") && !f.endsWith(".woff"))
        .map((f) => "/" + f);
      const root = decodeURIComponent(publicDir.pathname.replace(/^\/([A-Za-z]:)/, "$1"));
      const fromPublic = listPublic(root)
        .map((p) => "/" + relative(root, p).split("\\").join("/"))
        .filter((f) => !f.endsWith(".wav")); // the 350 KB demo noise is cached on first use instead
      const precache = [...new Set([...built, ...fromPublic])].sort();
      const version = createHash("sha256").update(precache.join("|")).digest("hex").slice(0, 12);
      this.emitFile({
        type: "asset",
        fileName: "sw.js",
        source: template.replace("__VERSION__", version).replace("__PRECACHE__", JSON.stringify(precache, null, 2)),
      });
    },
  };
}

// Dev: Vite on :5173 proxies the API and the WebSocket to the backend on :8000.
export default defineConfig({
  plugins: [react(), ustaadPwa()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/healthz": "http://127.0.0.1:8000",
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
  build: { outDir: "dist", sourcemap: false, chunkSizeWarningLimit: 1200 },
});
