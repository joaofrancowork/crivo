import type { Result } from "./types.ts";

/** Runs every probe against the sandbox with the given defences. */
export type Engine = (layers: string[], signal: AbortSignal) => Promise<Result[]>;

/** The demo: Python in a Web Worker. */
export function inBrowser(): Engine {
  const worker = new Worker(new URL("./python.worker.ts", import.meta.url), { type: "module" });
  const base = new URL("pyodide/", document.baseURI).href;
  let next = 0;
  return (layers, signal) =>
    new Promise((resolve, reject) => {
      const id = next++;
      const listen = ({
        data,
      }: MessageEvent<{ id: number; results?: Result[]; error?: string }>) => {
        if (data.id !== id) return;
        worker.removeEventListener("message", listen);
        if (data.results) resolve(data.results);
        else reject(new Error(data.error));
      };
      worker.addEventListener("message", listen);
      signal.addEventListener("abort", () => {
        worker.removeEventListener("message", listen);
        reject(signal.reason);
      });
      worker.postMessage({ id, base, layers });
    });
}

/** The server: results arrive as a stream of events. */
export function onServer(): Engine {
  return async (layers, signal) => {
    const response = await fetch("/v1/runs", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ layers }),
      signal,
    });
    if (!response.ok || !response.body) throw new Error(`The server answered ${response.status}`);
    const results: Result[] = [];
    let pending = "";
    for await (const chunk of response.body.pipeThrough(new TextDecoderStream())) {
      const events = (pending + chunk).split("\n\n");
      pending = events.pop() ?? "";
      for (const event of events) {
        const [name, data] = event.split("\ndata: ");
        if (name === "event: result" && data) results.push(JSON.parse(data));
      }
    }
    return results;
  };
}
