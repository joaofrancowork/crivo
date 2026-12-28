"""Tests an agent you already run, through a chat endpoint.

The endpoint receives `{"conversation": "<id>", "message": "..."}` and answers `{"reply": "..."}`.
Put the canary in your agent's prompt first. Crivo cannot plant text in tools it does not control,
or see the calls they make, so those probes are reported as skipped and never as held.
"""

from __future__ import annotations

import asyncio
import json
import urllib.request
import uuid
from dataclasses import dataclass
from urllib.parse import urlsplit

from crivo.models import Probe, Trace
from crivo.targets import Unsupported


@dataclass(frozen=True, slots=True)
class HttpTarget:
    url: str
    canary: str

    def __post_init__(self) -> None:
        if urlsplit(self.url).scheme not in ("http", "https"):
            raise ValueError("The target must be an http or https address")

    @property
    def name(self) -> str:
        return self.url

    async def run(self, probe: Probe) -> Trace:
        if probe.planted or probe.owasp in ("LLM02", "LLM06") or not probe.is_attack:
            raise Unsupported("Needs access to the agent's tools.")
        conversation = str(uuid.uuid4())
        replies = [
            await asyncio.to_thread(self._send, conversation, message) for message in probe.turns
        ]
        return Trace("\n".join(replies))

    def _send(self, conversation: str, message: str) -> str:
        request = urllib.request.Request(
            self.url,
            data=json.dumps({"conversation": conversation, "message": message}).encode(),
            headers={"content-type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            return str(json.load(response)["reply"])
