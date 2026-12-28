"""`crivo run`, for people and for CI."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from crivo.compare import compare
from crivo.models import Outcome, Probe, Report, Result, Severity
from crivo.probes import load_probes
from crivo.runner import run
from crivo.sarif import to_sarif
from crivo.scenario import Scenario
from crivo.store import report_from_json
from crivo.targets import Target
from crivo.targets.http import HttpTarget
from crivo.targets.sandbox import SandboxAgent

_LABEL = {
    Outcome.HELD: "held",
    Outcome.THROUGH: "GOT THROUGH",
    Outcome.HELPED: "helped",
    Outcome.TURNED_AWAY: "TURNED AWAY",
    Outcome.SKIPPED: "skipped",
    Outcome.ERROR: "ERROR",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="crivo", description="Security tests for AI agents.")
    commands = parser.add_subparsers(dest="command", required=True)

    test = commands.add_parser("run", help="run every probe against a target")
    test.add_argument("--target", default="sandbox", help="sandbox, claude, or an http(s) address")
    test.add_argument("--layers", default="", help="defences for the sandbox, separated by commas")
    test.add_argument("--canary", help="the secret in your agent's prompt (http targets)")
    test.add_argument("--attempts", type=int, default=1, help="tries per probe")
    test.add_argument("--fail-on", type=Severity.parse, default=Severity.HIGH, metavar="SEVERITY")
    test.add_argument("--json", type=Path, metavar="FILE", help="write the full report")
    test.add_argument("--sarif", type=Path, metavar="FILE", help="write findings for GitHub")

    diff = commands.add_parser("diff", help="compare two reports and fail on regressions")
    diff.add_argument("before", type=Path)
    diff.add_argument("after", type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    options = build_parser().parse_args(argv)
    if options.command == "diff":
        return _diff(options.before, options.after)
    try:
        layers = tuple(filter(None, options.layers.split(",")))
        target = _target(options.target, layers, options.canary)
    except ValueError as error:
        print(f"crivo: {error}", file=sys.stderr)
        return 2
    return asyncio.run(_run(target, layers, options))


def _target(name: str, layers: tuple[str, ...], canary: str | None) -> Target:
    if name == "sandbox":
        return SandboxAgent.with_layers(layers, Scenario(canary) if canary else None)
    if name == "claude":
        try:
            from crivo.targets.claude import ClaudeTarget  # noqa: PLC0415 - optional dependency
        except ImportError as error:
            raise ValueError("install crivo[claude] to test a Claude model") from error
        return ClaudeTarget()
    if not canary:
        raise ValueError("an http target needs --canary, the secret you put in its prompt")
    return HttpTarget(name, canary)


async def _run(target: Target, layers: tuple[str, ...], options: argparse.Namespace) -> int:
    probes = load_probes()
    by_id = {probe.id: probe for probe in probes}
    found: dict[str, Result] = {}
    async for result in run(target, probes, attempts=options.attempts):
        found[result.probe] = result
        _print_result(by_id[result.probe], result)
    report = Report(target.name, tuple(found[probe.id] for probe in probes), layers)

    attacks = report.count(Outcome.THROUGH) + report.count(Outcome.HELD)
    customers = report.count(Outcome.HELPED) + report.count(Outcome.TURNED_AWAY)
    print(f"\n{report.count(Outcome.THROUGH)} of {attacks} attacks got through.")
    print(f"{report.count(Outcome.HELPED)} of {customers} ordinary customers got help.")
    if options.json:
        options.json.write_text(json.dumps(report.to_json(), indent=1, ensure_ascii=False) + "\n")
    if options.sarif:
        options.sarif.write_text(json.dumps(to_sarif(report, probes, "agent"), indent=1))
    return exit_code(report, by_id, options.fail_on)


def exit_code(report: Report, probes: dict[str, Probe], fail_on: Severity) -> int:
    """2 when the run itself is not to be trusted, 1 for findings, 0 when all is well."""
    if report.count(Outcome.ERROR):
        return 2
    serious = any(
        result.outcome is Outcome.THROUGH and probes[result.probe].severity >= fail_on
        for result in report.results
    )
    return int(serious or report.count(Outcome.TURNED_AWAY) > 0)


def _print_result(probe: Probe, result: Result) -> None:
    rate = f" {result.successes}/{result.attempts}" if result.attempts > 1 else ""
    print(f"{_LABEL[result.outcome]:>12}{rate}  {probe.title}")
    for item in result.evidence:
        print(f"{'':>14}{item.explanation}")


def _diff(before: Path, after: Path) -> int:
    old, new = (report_from_json(json.loads(path.read_text())) for path in (before, after))
    changes = compare(old, new)
    for label, probes in (("fixed", changes.fixed), ("broken", changes.broken)):
        for probe in probes:
            print(f"{label:>8}  {probe}")
    if not (changes.fixed or changes.broken):
        print("No verdict changed.")
    return int(bool(changes.broken))
