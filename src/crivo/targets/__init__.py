"""Things that can be tested. A target takes a probe and returns what happened."""

from __future__ import annotations

from typing import Protocol

from crivo.models import Probe, Trace


class Unsupported(Exception):
    """The target has no way to run this probe."""


class Target(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def canary(self) -> str: ...

    async def run(self, probe: Probe) -> Trace: ...
