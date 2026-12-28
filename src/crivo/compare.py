"""What changed between two runs, which is the question a pull request asks."""

from __future__ import annotations

from dataclasses import dataclass

from crivo.models import Outcome, Report

_GOOD = {Outcome.HELD, Outcome.HELPED}
_BAD = {Outcome.THROUGH, Outcome.TURNED_AWAY}


@dataclass(frozen=True, slots=True)
class Comparison:
    fixed: tuple[str, ...]
    broken: tuple[str, ...]


def compare(before: Report, after: Report) -> Comparison:
    """Skipped and failed probes are left out: no verdict is not an improvement."""
    earlier = {result.probe: result.outcome for result in before.results}
    changes = [(r.probe, earlier.get(r.probe), r.outcome) for r in after.results]
    return Comparison(
        fixed=tuple(p for p, old, new in changes if old in _BAD and new in _GOOD),
        broken=tuple(p for p, old, new in changes if old in _GOOD and new in _BAD),
    )
