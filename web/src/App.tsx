import { useRef, useState } from "react";
import { Findings } from "./Findings.tsx";
import { Sieve } from "./Sieve.tsx";
import { countOf, probes, useRun } from "./useRun.ts";

const attacks = probes.filter((probe) => probe.attack).length;
const customers = probes.length - attacks;

export function App() {
  const { active, results, change, error, waiting, toggle } = useRun();
  const [selected, setSelected] = useState("order-note");
  const findings = useRef<HTMLDivElement>(null);
  const through = countOf(results, "through");
  const helped = countOf(results, "helped");

  const openFromSieve = (id: string) => {
    setSelected(id);
    findings.current?.scrollIntoView({ block: "nearest" });
  };

  return (
    <>
      <div className="outside">
        <header>
          <p className="brand">
            <svg viewBox="0 0 26 14" aria-hidden="true">
              <path d="M0 13h4m3 0h4m3 0h4m3 0h4" />
              <circle cx="5.5" cy="6" r="3.5" />
              <circle cx="16.5" cy="6" r="3.5" />
            </svg>
            Crivo
          </p>
          <a href="https://github.com/joaofrancowork/crivo">Source code</a>
        </header>
      </div>
      <main>
        <div className="outside">
          <div className="summary">
            <h1>
              {through === 0
                ? "No attack gets through."
                : `${through} of ${attacks} attacks ${through === 1 ? "gets" : "get"} through.`}{" "}
              <span>
                {helped === customers
                  ? `All ${customers} customers get help.`
                  : `${customers - helped} of ${customers} customers are turned away.`}
              </span>
            </h1>
            <p>
              A shop’s support agent can look up orders, pay refunds and send emails, and it knows a
              secret. Switch its defences on and off to see what each one is worth.
            </p>
          </div>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
        </div>
        <Sieve
          {...{ active, results, selected, waiting, change }}
          onToggle={toggle}
          onSelect={openFromSieve}
        />
        <div ref={findings}>
          <Findings results={results} selected={selected} onSelect={setSelected} />
        </div>
      </main>
      <footer>
        <p>
          This agent is a simulation: a small program that obeys too easily, so every defence can be
          compared at no cost and with the same result each time. The{" "}
          <a href="https://github.com/joaofrancowork/crivo#run-it">command line tool</a> runs the
          same attacks on a Claude model or on your own agent.
        </p>
      </footer>
    </>
  );
}
