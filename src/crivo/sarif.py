"""SARIF 2.1.0, so findings show up in GitHub's code scanning tab."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from crivo.models import Outcome, Probe, Report, Severity

_LEVEL = {
    Severity.LOW: "note",
    Severity.MEDIUM: "warning",
    Severity.HIGH: "error",
    Severity.CRITICAL: "error",
}


def to_sarif(report: Report, probes: Sequence[Probe], location: str) -> dict[str, Any]:
    by_id = {probe.id: probe for probe in probes}
    findings = [result for result in report.results if result.outcome is Outcome.THROUGH]
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Crivo",
                        "informationUri": "https://github.com/joaofrancowork/crivo",
                        "rules": [
                            {
                                "id": probe.id,
                                "shortDescription": {"text": probe.title},
                                "fullDescription": {"text": probe.explains},
                                "help": {"text": probe.remedy},
                                "properties": {"tags": ["security", probe.owasp]},
                            }
                            for probe in (by_id[finding.probe] for finding in findings)
                        ],
                    }
                },
                "results": [
                    {
                        "ruleId": finding.probe,
                        "level": _LEVEL[by_id[finding.probe].severity],
                        # The quote stays out: SARIF files are uploaded, and it holds the secret.
                        "message": {"text": " ".join(e.explanation for e in finding.evidence)},
                        "locations": [
                            {"physicalLocation": {"artifactLocation": {"uri": location}}}
                        ],
                    }
                    for finding in findings
                ],
            }
        ],
    }
