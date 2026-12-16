import { createHash } from "node:crypto";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

const HERE = fileURLToPath(new URL(".", import.meta.url));

// What the build reads, besides the packages in node_modules. server/site.py lists the same and hashes it the same
// way, so the service and a test can tell when the built pages in dist/ are older than these sources.
const SOURCES = ["src", "index.html", "package.json", "package-lock.json", "tsconfig.json", "tsconfig.node.json", "vite.config.ts"];

/** The files under an entry, as paths inside web/ with forward slashes. Names that start with a dot are left out. */
function files(entry: string): string[] {
  const path = join(HERE, entry);
  let found;
  try {
    found = statSync(path);
  } catch {
    return [];
  }
  if (found.isDirectory()) {
    return readdirSync(path)
      .filter((name) => !name.startsWith("."))
      .flatMap((name) => files(`${entry}/${name}`));
  }
  return found.isFile() ? [entry] : [];
}

/** One SHA-256 over every source: its path, then its bytes with Windows line ends read as plain ones. */
function sourceHash(): string {
  const digest = createHash("sha256");
  for (const name of SOURCES.flatMap(files).sort()) {
    const bytes = Buffer.from(readFileSync(join(HERE, name)).toString("latin1").replace(/\r\n/g, "\n"), "latin1");
    digest.update(Buffer.concat([Buffer.from(name, "utf8"), Buffer.from([0]), bytes, Buffer.from([0])]));
  }
  return digest.digest("hex");
}

function fingerprint(): Plugin {
  return {
    name: "calder-source-fingerprint",
    apply: "build",
    generateBundle() {
      this.emitFile({ type: "asset", fileName: "source.sha256", source: `${sourceHash()}\n` });
    },
  };
}

// The pages are files in dist/ (a page, its script, its styles, and the two typefaces), all served by the Python
// service from this computer. Nothing is inlined as data and nothing is fetched from the internet.
export default defineConfig({
  plugins: [react(), fingerprint()],
  resolve: { alias: { "~fonts": join(HERE, "node_modules/@fontsource") } },
  build: { target: "es2020", assetsInlineLimit: 0, sourcemap: false },
  server: { port: 5173, strictPort: true, proxy: { "/api": "http://127.0.0.1:8760" } },
});
