import type { CSSProperties } from "react";
import { layers, probes, type Results } from "./useRun.ts";

const groups = [...new Set(probes.map((probe) => probe.group))];
/** One empty column between groups. */
const columnOf = new Map(
  probes.map((probe, index) => [probe.id, index + groups.indexOf(probe.group)]),
);
const columns = probes.length + groups.length - 1;

interface Props {
  active: ReadonlySet<string>;
  results: Results;
  selected: string;
  waiting: boolean;
  change: string;
  onToggle(id: string): void;
  onSelect(id: string): void;
}

/**
 * Every dot falls until something stops it. The mesh it rests on is the defence that caught it, and
 * the white floor is the inside of the agent.
 */
export function Sieve(props: Props) {
  const { active, results, selected, waiting, change, onToggle, onSelect } = props;
  return (
    <section
      className="sieve"
      aria-label="Defences"
      aria-busy={waiting}
      style={{ "--columns": columns } as CSSProperties}
    >
      <div className="groups" aria-hidden="true">
        {groups.map((group) => {
          const members = probes.filter((probe) => probe.group === group);
          const start = columnOf.get(members[0]?.id ?? "") ?? 0;
          return (
            <span key={group} style={{ gridColumn: `${start + 1} / span ${members.length}` }}>
              {group}
            </span>
          );
        })}
      </div>

      {layers.map((layer) => (
        <div className="layer" key={layer.id} data-on={active.has(layer.id)}>
          <button
            type="button"
            role="switch"
            aria-checked={active.has(layer.id)}
            onClick={() => onToggle(layer.id)}
          >
            <span className="knob" />
            <span>
              <strong>{layer.name}</strong>
              <small>{layer.summary}</small>
            </span>
          </button>
          <span className="mesh" />
        </div>
      ))}

      <div className="floor">
        <p role="status">{waiting ? "Running 34 conversations…" : change}</p>
      </div>

      <div className="dots" aria-hidden="true">
        {probes.map((probe) => {
          const result = results.get(probe.id);
          const stopped = result && (result.outcome === "held" || result.outcome === "turned_away");
          const caughtAt = layers.findIndex((layer) => layer.id === result?.trace.stopped_by);
          const row = stopped && caughtAt >= 0 ? caughtAt + 1 : layers.length + 1;
          return (
            // The list below offers the same choice to keyboards and screen readers.
            <button
              type="button"
              tabIndex={-1}
              key={probe.id}
              className="dot"
              title={probe.title}
              data-customer={!probe.attack}
              data-selected={probe.id === selected}
              onClick={() => onSelect(probe.id)}
              style={
                {
                  "--column": columnOf.get(probe.id),
                  "--row-index": row,
                  "--size": probe.attack ? 0.38 + probe.severity * 0.13 : 0.66,
                } as CSSProperties
              }
            />
          );
        })}
      </div>
    </section>
  );
}
