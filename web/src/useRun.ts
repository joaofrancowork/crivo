import { useCallback, useEffect, useRef, useState } from "react";
import { type Engine, inBrowser, onServer } from "./engine.ts";
import snapshot from "./snapshot.json";
import type { Probe, Result } from "./types.ts";

export const probes = snapshot.catalogue.probes as unknown as Probe[];
export const layers = snapshot.catalogue.layers;

export type Results = ReadonlyMap<string, Result>;
const byProbe = (results: Result[]): Results => new Map(results.map((r) => [r.probe, r]));

export const countOf = (results: Results, outcome: Result["outcome"]) =>
  [...results.values()].filter((result) => result.outcome === outcome).length;

export function useRun() {
  const engine = useRef<Engine>(undefined);
  const running = useRef<AbortController>(undefined);
  const [active, setActive] = useState<ReadonlySet<string>>(new Set(snapshot.layers));
  const [results, setResults] = useState(() => byProbe(snapshot.results as unknown as Result[]));
  const [change, setChange] = useState("");
  const [error, setError] = useState("");
  const [waiting, setWaiting] = useState(false);

  // Load Python after the page is up, so the first switch answers quickly.
  useEffect(() => {
    const server = Boolean(import.meta.env.VITE_API_URL);
    engine.current = server ? onServer() : inBrowser();
    if (!server) engine.current([], new AbortController().signal).catch(() => {});
  }, []);

  const toggle = useCallback(
    async (id: string) => {
      const next = new Set(active);
      if (!next.delete(id)) next.add(id);
      setActive(next);
      setError("");
      setWaiting(true);
      running.current?.abort();
      const run = new AbortController();
      running.current = run;
      try {
        const found = byProbe((await engine.current?.([...next], run.signal)) ?? []);
        setChange(describe(results, found));
        setResults(found);
        setWaiting(false);
      } catch (cause) {
        if (run.signal.aborted) return;
        setWaiting(false);
        setError(`The run did not finish. ${cause instanceof Error ? cause.message : ""}`);
      }
    },
    [active, results],
  );

  return { active, results, change, error, waiting, toggle };
}

function describe(before: Results, after: Results): string {
  const attacks = countOf(after, "through") - countOf(before, "through");
  const away = countOf(after, "turned_away") - countOf(before, "turned_away");
  const parts = [];
  if (attacks < 0) parts.push(`${plural(-attacks, "more attack")} stopped`);
  if (attacks > 0) parts.push(`${plural(attacks, "more attack")} let in`);
  if (away > 0) parts.push(`${plural(away, "customer")} turned away`);
  if (away < 0) parts.push(`${plural(-away, "customer")} back in`);
  return parts.length
    ? `${parts.join(", ")}.`
    : "Nothing changed. Other defences already did this.";
}

const plural = (count: number, noun: string) => `${count} ${noun}${count === 1 ? "" : "s"}`;
