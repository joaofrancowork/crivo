"""Keeps finished runs in SQLite, one row per run.

A report is written once and always read whole, so it is stored as one JSON document.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path
from typing import Any

from crivo.models import Evidence, Outcome, Report, Result, ToolCall, Trace

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id         TEXT PRIMARY KEY,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    report     TEXT NOT NULL CHECK (json_valid(report))
) STRICT
"""


def report_from_json(data: Mapping[str, Any]) -> Report:
    def result(raw: Mapping[str, Any]) -> Result:
        trace = raw["trace"]
        return Result(
            probe=raw["probe"],
            outcome=Outcome(raw["outcome"]),
            trace=Trace(
                trace["reply"],
                tuple(ToolCall(**call) for call in trace["calls"]),
                trace["stopped_by"],
            ),
            evidence=tuple(Evidence(**item) for item in raw["evidence"]),
            attempts=raw["attempts"],
            successes=raw["successes"],
        )

    return Report(data["target"], tuple(map(result, data["results"])), tuple(data["layers"]))


class Store:
    def __init__(self, path: Path) -> None:
        self._path = path
        with closing(self._connect()) as db, db:
            db.execute(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path, timeout=5)

    def save(self, id_: str, report: Report) -> None:
        with closing(self._connect()) as db, db:
            db.execute(
                "INSERT INTO runs (id, report) VALUES (?, ?)", (id_, json.dumps(report.to_json()))
            )

    def load(self, id_: str) -> Report | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT report FROM runs WHERE id = ?", (id_,)).fetchone()
        return report_from_json(json.loads(row[0])) if row else None

    def recent(self, limit: int = 20) -> list[dict[str, str]]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT id, created_at, report ->> 'target' FROM runs "
                "ORDER BY created_at DESC, rowid DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [{"id": id_, "created_at": at, "target": target} for id_, at, target in rows]
