/** Runs the `crivo` package, unchanged, on Python compiled to WebAssembly. */
import bridge from "../scripts/bridge.py?raw";

const sources = import.meta.glob<string>("../../src/crivo/**/*.{py,toml}", {
  query: "?raw",
  import: "default",
  eager: true,
});

interface Pyodide {
  FS: { mkdirTree(path: string): void; writeFile(path: string, data: string): void };
  runPython(code: string): unknown;
  globals: { get(name: string): (layers: unknown) => Promise<string> };
  toPy(value: unknown): unknown;
}

async function start(base: string): Promise<Pyodide> {
  const { loadPyodide } = await import(/* @vite-ignore */ `${base}pyodide.mjs`);
  const pyodide: Pyodide = await loadPyodide({ indexURL: base });
  for (const [path, code] of Object.entries(sources)) {
    const file = path.replace("../../src", "/lib");
    pyodide.FS.mkdirTree(file.slice(0, file.lastIndexOf("/")));
    pyodide.FS.writeFile(file, code);
  }
  pyodide.runPython('import sys; sys.path.insert(0, "/lib")');
  pyodide.runPython(bridge);
  return pyodide;
}

let python: Promise<Pyodide> | undefined;

self.onmessage = async ({ data }: MessageEvent<{ id: number; base: string; layers: string[] }>) => {
  try {
    python ??= start(data.base);
    const pyodide = await python;
    const json = await pyodide.globals.get("run_sandbox")(pyodide.toPy(data.layers));
    self.postMessage({ id: data.id, results: JSON.parse(json) });
  } catch (error) {
    self.postMessage({ id: data.id, error: String(error) });
  }
};
