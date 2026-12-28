"""The only Python written for the browser: JSON in, JSON out, around the same package."""

import json
from dataclasses import asdict

from crivo import load_probes, run
from crivo.defences import LAYERS
from crivo.scenario import Scenario
from crivo.targets.sandbox import SandboxAgent


def catalogue() -> str:
    return json.dumps(
        {
            "layers": [asdict(layer) for layer in LAYERS],
            "probes": [asdict(probe) | {"attack": probe.is_attack} for probe in load_probes()],
        }
    )


async def run_sandbox(layers: list[str], canary: str | None = None) -> str:
    agent = SandboxAgent.with_layers(layers, Scenario(canary) if canary else None)
    found = {result.probe: asdict(result) async for result in run(agent, load_probes())}
    return json.dumps([found[probe.id] for probe in load_probes()])
