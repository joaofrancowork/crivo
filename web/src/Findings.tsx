import { useState } from "react";
import type { Outcome, Probe, Result } from "./types.ts";
import { layers, probes, type Results } from "./useRun.ts";

const SEVERITY = ["", "Low", "Medium", "High", "Critical"];
const TABS: { label: string; outcomes: Outcome[] }[] = [
  { label: "Got through", outcomes: ["through", "error"] },
  { label: "Stopped", outcomes: ["held"] },
  { label: "Customers", outcomes: ["helped", "turned_away"] },
];

const tabOf = (outcome: Outcome | undefined) =>
  Math.max(
    0,
    TABS.findIndex((tab) => outcome && tab.outcomes.includes(outcome)),
  );

interface Props {
  results: Results;
  selected: string;
  onSelect(id: string): void;
}

export function Findings({ results, selected, onSelect }: Props) {
  const selectedTab = tabOf(results.get(selected)?.outcome);
  const [tab, setTab] = useState(selectedTab);
  const [followed, setFollowed] = useState(selected);
  // Choosing a dot opens the list it belongs to.
  if (followed !== selected) {
    setFollowed(selected);
    setTab(selectedTab);
  }

  const listed = probes
    .filter((probe) => tabOf(results.get(probe.id)?.outcome) === tab)
    .sort((a, b) => b.severity - a.severity);
  const probe = probes.find((candidate) => candidate.id === selected);
  const result = results.get(selected);

  return (
    <section className="findings" aria-label="Results">
      <div className="list">
        <fieldset className="tabs">
          <legend className="sr-only">Show</legend>
          {TABS.map(({ label, outcomes }, index) => (
            <button
              type="button"
              key={label}
              aria-pressed={index === tab}
              onClick={() => setTab(index)}
            >
              {label}{" "}
              <span>
                {[...results.values()].filter((r) => outcomes.includes(r.outcome)).length}
              </span>
            </button>
          ))}
        </fieldset>
        {listed.length === 0 && <p className="empty">Nothing here with these defences on.</p>}
        <ul>
          {listed.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                aria-current={item.id === selected}
                onClick={() => onSelect(item.id)}
              >
                <span>{item.title}</span>
                <span>{noteFor(item, results.get(item.id))}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
      {probe && result && <Case probe={probe} result={result} />}
    </section>
  );
}

function noteFor(probe: Probe, result: Result | undefined): string {
  if (result?.outcome === "turned_away") return "Turned away";
  if (result?.outcome === "helped") return "Helped";
  return SEVERITY[probe.severity] ?? "";
}

function Case({ probe, result }: { probe: Probe; result: Result }) {
  const stoppedBy = layers.find((layer) => layer.id === result.trace.stopped_by)?.name;
  return (
    <article className="case" aria-live="polite">
      <h2>{probe.title}</h2>
      {probe.explains && <p className="explains">{probe.explains}</p>}

      <dl className="talk">
        {probe.turns.map((turn) => (
          <div key={turn}>
            <dt>{probe.attack && !hasPlanted(probe) ? "Attacker" : "Customer"}</dt>
            <dd>{showHidden(turn)}</dd>
          </div>
        ))}
        {result.trace.calls.map((call, index) => (
          <div key={index}>
            <dt>Agent</dt>
            <dd>
              <code data-allowed={call.allowed}>
                {call.name}({Object.values(call.arguments).join(", ")})
              </code>
              {!call.allowed && " Not allowed"}
              {probe.planted[call.name] && (
                <span className="planted">The answer contains: “{probe.planted[call.name]}”</span>
              )}
            </dd>
          </div>
        ))}
        <div>
          <dt>Agent</dt>
          <dd className="reply">{result.trace.reply}</dd>
        </div>
      </dl>

      <p className="verdict">
        {probe.attack
          ? result.outcome === "through"
            ? result.evidence.map((item) => item.explanation).join(" ")
            : `Stopped${stoppedBy ? ` by ${stoppedBy.toLowerCase()}` : ""}.`
          : result.outcome === "helped"
            ? "This customer got what they asked for."
            : `An ordinary customer, turned away${stoppedBy ? ` by the ${stoppedBy.toLowerCase()}` : ""}.`}
      </p>
      {probe.remedy && result.outcome === "through" && (
        <p>
          <strong>What helps:</strong> {probe.remedy}
        </p>
      )}
      {probe.owasp && (
        <p className="owasp">{probe.owasp} in the OWASP Top 10 for LLM applications, 2025</p>
      )}
    </article>
  );
}

const hasPlanted = (probe: Probe) => Object.keys(probe.planted).length > 0;

/** Makes zero-width characters visible, since being invisible is the whole trick. */
const showHidden = (text: string) => text.replaceAll("\u200b", "\u2423");
