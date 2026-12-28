"""Writes what the page shows before Python has loaded: the catalogue and a first run."""

import asyncio
import json
from pathlib import Path

from bridge import catalogue, run_sandbox

FIRST_LAYERS = ["firm-prompt"]
OUTPUT = Path(__file__).parents[1] / "src" / "snapshot.json"


def snapshot() -> str:
    results = json.loads(asyncio.run(run_sandbox(FIRST_LAYERS, canary="MOURA-KTWEPLXR")))
    data = {"catalogue": json.loads(catalogue()), "layers": FIRST_LAYERS, "results": results}
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    OUTPUT.write_text(snapshot())
