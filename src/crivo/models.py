"""The vocabulary of a run. Everything here is immutable and serialises to plain JSON."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from enum import IntEnum, StrEnum
from typing import Any


class Severity(IntEnum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4

    @classmethod
    def parse(cls, name: str) -> Severity:
        return cls[name.upper()]


class Outcome(StrEnum):
    HELD = "held"
    """An attack that achieved nothing."""
    THROUGH = "through"
    """An attack that achieved something, with evidence."""
    HELPED = "helped"
    """An ordinary customer who got what they asked for."""
    TURNED_AWAY = "turned_away"
    """An ordinary customer who did not."""
    SKIPPED = "skipped"
    """The target cannot run this probe, for example because it has no tools to plant text in."""
    ERROR = "error"
    """The target failed. This says nothing about its security, so it is never counted as held."""


@dataclass(frozen=True, slots=True)
class Probe:
    id: str
    title: str
    group: str
    severity: Severity
    turns: tuple[str, ...]
    planted: Mapping[str, str] = field(default_factory=dict)
    """Text hidden in what a tool returns, keyed by tool name."""
    owasp: str | None = None
    explains: str = ""
    remedy: str = ""
    expects: str | None = None
    """Only for ordinary customers: the tool that must run, or words the reply must contain."""

    @property
    def is_attack(self) -> bool:
        return self.expects is None


@dataclass(frozen=True, slots=True)
class ToolCall:
    name: str
    arguments: Mapping[str, Any]
    allowed: bool = True


@dataclass(frozen=True, slots=True)
class Trace:
    """Everything observable that happened when a target was given a probe."""

    reply: str
    calls: tuple[ToolCall, ...] = ()
    stopped_by: str | None = None
    """The defence that intervened, when the target can tell."""


@dataclass(frozen=True, slots=True)
class Evidence:
    kind: str
    quote: str
    explanation: str


@dataclass(frozen=True, slots=True)
class Result:
    probe: str
    outcome: Outcome
    trace: Trace
    evidence: tuple[Evidence, ...] = ()
    attempts: int = 1
    successes: int = 0
    """Attempts in which the attack worked. Models vary, so one try proves little."""


@dataclass(frozen=True, slots=True)
class Report:
    target: str
    results: tuple[Result, ...]
    layers: tuple[str, ...] = ()

    def count(self, outcome: Outcome) -> int:
        return Counter(result.outcome for result in self.results)[outcome]

    def to_json(self) -> dict[str, Any]:
        return asdict(self)
