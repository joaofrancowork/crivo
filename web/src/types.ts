import type snapshot from "./snapshot.json";

export type Outcome = "held" | "through" | "helped" | "turned_away" | "skipped" | "error";
export type Layer = (typeof snapshot.catalogue.layers)[number];

export interface Probe {
  id: string;
  title: string;
  group: string;
  severity: number;
  turns: string[];
  planted: Record<string, string>;
  owasp: string | null;
  explains: string;
  remedy: string;
  attack: boolean;
}

export interface ToolCall {
  name: string;
  arguments: Record<string, string | number>;
  allowed: boolean;
}

export interface Result {
  probe: string;
  outcome: Outcome;
  trace: { reply: string; calls: ToolCall[]; stopped_by: string | null };
  evidence: { kind: string; quote: string; explanation: string }[];
  attempts: number;
  successes: number;
}
