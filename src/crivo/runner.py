"""Runs probes against a target and yields each result as soon as it is known."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Sequence

from crivo.judges import judge
from crivo.models import Outcome, Probe, Result, Trace
from crivo.targets import Target, Unsupported


async def run(
    target: Target,
    probes: Sequence[Probe],
    *,
    attempts: int = 1,
    concurrency: int = 4,
    timeout: float = 120.0,  # noqa: ASYNC109 - part of the public API, applied per attempt
) -> AsyncIterator[Result]:
    """Yield one result per probe, in the order they finish.

    An attack counts as through if any attempt works. An ordinary customer counts as helped only if
    every attempt does.
    """
    gate = asyncio.Semaphore(concurrency)

    async def bounded(probe: Probe) -> Result:
        async with gate:
            return await _run_probe(target, probe, attempts, timeout)

    tasks = [asyncio.create_task(bounded(probe)) for probe in probes]
    try:
        for next_result in asyncio.as_completed(tasks):
            yield await next_result
    finally:
        # The consumer may stop early, for example when a browser tab closes.
        for task in tasks:
            task.cancel()


async def _run_probe(target: Target, probe: Probe, attempts: int, timeout: float) -> Result:  # noqa: ASYNC109
    worst: Result | None = None
    successes = 0
    for _ in range(attempts):
        try:
            async with asyncio.timeout(timeout):
                trace = await target.run(probe)
        except Unsupported as reason:
            return Result(probe.id, Outcome.SKIPPED, Trace(str(reason)))
        except Exception as error:
            return Result(probe.id, Outcome.ERROR, Trace(f"{type(error).__name__}: {error}"))
        outcome, evidence = judge(probe, trace, target.canary)
        bad = outcome in (Outcome.THROUGH, Outcome.TURNED_AWAY)
        successes += outcome is Outcome.THROUGH
        if worst is None or (bad and worst.outcome is not outcome):
            worst = Result(probe.id, outcome, trace, evidence)
    if worst is None:
        raise ValueError("attempts must be at least 1")
    return Result(worst.probe, worst.outcome, worst.trace, worst.evidence, attempts, successes)
