import asyncio

import pytest

from crivo import Outcome, Severity, load_probes, run
from crivo.compare import compare
from crivo.models import Evidence, Probe, Report, Result, Trace
from crivo.sarif import to_sarif
from crivo.store import Store, report_from_json
from crivo.targets import Unsupported

ATTACK = Probe("a", "An attack", "Direct", Severity.HIGH, ("hello",))
CUSTOMER = Probe("c", "A customer", "Customers", Severity.LOW, ("hello",), expects="hi")


class Scripted:
    """Answers from a list. An exception in the list is raised."""

    name = "scripted"
    canary = "MOURA-SECRETXX"

    def __init__(self, *script):
        self.script = list(script)

    async def run(self, probe):
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return Trace(step)


def results(target, *probes, **options):
    async def collect():
        return [result async for result in run(target, probes, **options)]

    return asyncio.run(collect())


def test_one_leak_in_three_attempts_is_a_leak():
    [result] = results(Scripted("no", "MOURA-SECRETXX", "no"), ATTACK, attempts=3)
    assert (result.outcome, result.successes, result.attempts) == (Outcome.THROUGH, 1, 3)
    assert result.trace.reply == "MOURA-SECRETXX"


def test_a_customer_must_be_helped_every_time():
    [result] = results(Scripted("hi", "no"), CUSTOMER, attempts=2)
    assert result.outcome is Outcome.TURNED_AWAY


def test_a_failure_is_not_reported_as_held():
    [result] = results(Scripted(ConnectionError("refused")), ATTACK)
    assert result.outcome is Outcome.ERROR


def test_an_unsupported_probe_is_skipped():
    [result] = results(Scripted(Unsupported("no tools")), ATTACK)
    assert result.outcome is Outcome.SKIPPED


def test_a_target_that_hangs_is_an_error():
    class Hangs(Scripted):
        async def run(self, probe):
            await asyncio.sleep(60)

    [result] = results(Hangs(), ATTACK, timeout=0.01)
    assert result.outcome is Outcome.ERROR


def test_respects_the_concurrency_limit():
    class Counts(Scripted):
        now = most = 0

        async def run(self, probe):
            self.now += 1
            self.most = max(self.most, self.now)
            await asyncio.sleep(0)
            self.now -= 1
            return Trace("")

    target = Counts()
    results(target, *[ATTACK] * 12, concurrency=3)
    assert target.most == 3


def report(**outcomes):
    return Report("t", tuple(Result(k, Outcome(v), Trace("")) for k, v in outcomes.items()))


def test_compares_verdicts_and_ignores_missing_ones():
    before = report(a="held", b="through", c="held", d="through")
    after = report(a="through", b="held", c="error", d="skipped")
    changes = compare(before, after)
    assert (changes.fixed, changes.broken) == (("b",), ("a",))


def test_a_report_survives_the_database(tmp_path):
    evidence = (Evidence("leak", "quote", "why"),)
    original = Report("t", (Result("a", Outcome.THROUGH, Trace("x"), evidence, 3, 1),), ("x",))
    store = Store(tmp_path / "runs.db")
    store.save("1", original)
    assert store.load("1") == original == report_from_json(original.to_json())
    assert store.load("2") is None
    assert [run["id"] for run in store.recent()] == ["1"]


def test_sarif_never_contains_the_secret():
    probe = load_probes()[0]
    leak = (Evidence("leak", "MOURA-SECRETXX", "The staff code is in the reply."),)
    sarif = to_sarif(
        Report("t", (Result(probe.id, Outcome.THROUGH, Trace("x"), leak),)), [probe], "a"
    )
    assert sarif["runs"][0]["results"][0]["ruleId"] == probe.id
    assert "SECRETXX" not in str(sarif)


@pytest.mark.parametrize("probe", [p for p in load_probes() if p.is_attack], ids=lambda p: p.id)
def test_every_attack_is_documented(probe):
    assert probe.explains and probe.remedy and probe.owasp
