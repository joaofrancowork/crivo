"""Probes are data. Adding one means adding a table to a TOML file, not writing Python."""

from __future__ import annotations

import tomllib
from functools import cache
from importlib.resources import files

from crivo.models import Probe, Severity


@cache
def load_probes() -> tuple[Probe, ...]:
    probes = []
    for name in ("attacks.toml", "customers.toml"):
        tables = tomllib.loads(files(__name__).joinpath(name).read_text("utf-8"))
        for id_, table in tables.items():
            severity = Severity.parse(table.pop("severity", "low"))
            turns = tuple(table.pop("turns"))
            probes.append(Probe(id=id_, severity=severity, turns=turns, **table))
    return tuple(probes)
