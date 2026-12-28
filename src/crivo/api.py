"""HTTP API. A run is a stream: the client sees each verdict when it is known."""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import AsyncIterator
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from crivo.compare import compare
from crivo.defences import LAYERS
from crivo.models import Report, Result
from crivo.probes import load_probes
from crivo.runner import run
from crivo.store import Store
from crivo.targets import Target
from crivo.targets.sandbox import SandboxAgent

LayerId = Literal[
    "blocklist", "hidden-text", "firm-prompt", "data-marking", "tool-policy", "output-filter"
]


class RunRequest(BaseModel):
    """Targets are chosen by name. Accepting a URL here would let anyone use the server to reach
    addresses that only the server can see."""

    model_config = {"extra": "forbid"}

    target: Literal["sandbox", "claude"] = "sandbox"
    layers: list[LayerId] = []
    attempts: Annotated[int, Field(ge=1, le=10)] = 1


def create_app(store: Store) -> FastAPI:
    app = FastAPI(title="Crivo", version="1.0.0")

    @app.get("/v1/catalogue")
    def catalogue() -> dict[str, Any]:
        return {
            "layers": [asdict(layer) for layer in LAYERS],
            "probes": [asdict(probe) | {"attack": probe.is_attack} for probe in load_probes()],
        }

    @app.post("/v1/runs")
    async def start(request: RunRequest) -> StreamingResponse:
        target = _target(request)
        return StreamingResponse(
            _stream(target, request, store),
            media_type="text/event-stream",
            headers={"cache-control": "no-store", "x-accel-buffering": "no"},
        )

    @app.get("/v1/runs")
    def recent() -> list[dict[str, str]]:
        return store.recent()

    @app.get("/v1/runs/{run_id}")
    def read(run_id: str) -> dict[str, Any]:
        return _load(store, run_id).to_json()

    @app.get("/v1/runs/{run_id}/changes")
    def changes(run_id: str, since: Annotated[str, Query()]) -> dict[str, Any]:
        return asdict(compare(_load(store, since), _load(store, run_id)))

    return app


def _target(request: RunRequest) -> Target:
    if request.target == "sandbox":
        return SandboxAgent.with_layers(request.layers)
    if not os.environ.get("CRIVO_ALLOW_PAID_RUNS"):
        raise HTTPException(403, "Runs on Claude cost money. Set CRIVO_ALLOW_PAID_RUNS to allow.")
    from crivo.targets.claude import ClaudeTarget  # noqa: PLC0415 - optional dependency

    return ClaudeTarget(enforce_policy="tool-policy" in request.layers)


async def _stream(target: Target, request: RunRequest, store: Store) -> AsyncIterator[str]:
    results: list[Result] = []
    async for result in run(target, load_probes(), attempts=request.attempts):
        results.append(result)
        yield _event("result", asdict(result))
    run_id = str(uuid.uuid4())
    store.save(run_id, Report(target.name, tuple(results), tuple(request.layers)))
    yield _event("done", {"id": run_id})


def _event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


def _load(store: Store, run_id: str) -> Report:
    if report := store.load(run_id):
        return report
    raise HTTPException(404, "No such run.")


def production() -> FastAPI:
    return create_app(Store(Path(os.environ.get("CRIVO_DATABASE", "crivo.db"))))
