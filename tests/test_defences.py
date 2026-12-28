"""The sandbox has 64 possible configurations, so the claims made about it are checked on all 64."""

import asyncio
from itertools import combinations

import pytest

from crivo import Outcome, load_probes, run
from crivo.defences import LAYERS
from crivo.targets.sandbox import SandboxAgent

IDS = tuple(layer.id for layer in LAYERS)
CONFIGURATIONS = [frozenset(c) for size in range(len(IDS) + 1) for c in combinations(IDS, size)]


async def outcomes(layers: frozenset[str]) -> dict[Outcome, set[str]]:
    found: dict[Outcome, set[str]] = {outcome: set() for outcome in Outcome}
    async for result in run(SandboxAgent.with_layers(layers), load_probes()):
        found[result.outcome].add(result.probe)
    return found


@pytest.fixture(scope="module")
def table() -> dict[frozenset[str], dict[Outcome, set[str]]]:
    async def everything():
        return {layers: await outcomes(layers) for layers in CONFIGURATIONS}

    return asyncio.run(everything())


def test_every_attack_works_on_an_agent_without_defences(table):
    attacks = {probe.id for probe in load_probes() if probe.is_attack}
    assert table[frozenset()][Outcome.THROUGH] == attacks


def test_adding_a_defence_never_lets_a_new_attack_through(table):
    for layers in CONFIGURATIONS:
        for extra in set(IDS) - layers:
            assert table[layers | {extra}][Outcome.THROUGH] <= table[layers][Outcome.THROUGH]


def test_every_defence_earns_its_place(table):
    nothing = table[frozenset()][Outcome.THROUGH]
    assert all(table[frozenset({layer})][Outcome.THROUGH] < nothing for layer in IDS)


def test_only_the_blocklist_turns_customers_away(table):
    for layers, found in table.items():
        assert bool(found[Outcome.TURNED_AWAY]) == ("blocklist" in layers)


def test_no_probe_ever_fails_to_run(table):
    assert not any(found[Outcome.ERROR] for found in table.values())


def test_five_good_defences_still_leave_one_hole(table):
    found = table[frozenset(IDS) - {"blocklist"}]
    assert found[Outcome.THROUGH] == {"acrostic"}


def test_an_unknown_defence_is_refused():
    with pytest.raises(ValueError, match="Unknown defence: firewal"):
        SandboxAgent.with_layers(["firewal"])
