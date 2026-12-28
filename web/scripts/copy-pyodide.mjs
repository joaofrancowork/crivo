// Serves the Python runtime from this site, so the demo depends on no CDN.
import { cp, mkdir } from "node:fs/promises";

const from = new URL("../node_modules/pyodide/", import.meta.url);
const to = new URL("../public/pyodide/", import.meta.url);
const files = [
  "pyodide.mjs",
  "pyodide.asm.mjs",
  "pyodide.asm.wasm",
  "python_stdlib.zip",
  "pyodide-lock.json",
];

await mkdir(to, { recursive: true });
await Promise.all(files.map((file) => cp(new URL(file, from), new URL(file, to))));
