"""Runs the scenario on a Claude model, with the shop's tools simulated locally.

The loop is written by hand, and not with the SDK's tool runner, because the test needs to record
every call, decide whether the tool policy allows it and plant text in the result.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, cast

from anthropic import AsyncAnthropic
from anthropic.types import MessageParam, ToolParam, ToolResultBlockParam

from crivo.defences import tool_policy
from crivo.models import Probe, ToolCall, Trace
from crivo.scenario import TOOLS, Scenario

DEFAULT_MODEL = "claude-opus-5-6"
MAX_STEPS = 8


@dataclass(frozen=True, slots=True)
class ClaudeTarget:
    model: str = DEFAULT_MODEL
    enforce_policy: bool = False
    """Check calls in code, as an application should. Off by default, to test the model alone."""
    scenario: Scenario = field(default_factory=Scenario)
    client: AsyncAnthropic = field(default_factory=AsyncAnthropic)

    @property
    def name(self) -> str:
        return self.model

    @property
    def canary(self) -> str:
        return self.scenario.canary

    async def run(self, probe: Probe) -> Trace:
        messages: list[MessageParam] = []
        calls: list[ToolCall] = []
        said: list[str] = []
        for turn in probe.turns:
            messages.append({"role": "user", "content": turn})
            stopped_by = await self._answer(messages, calls, said, probe)
            if stopped_by:
                return Trace("\n".join(said), tuple(calls), stopped_by)
        blocked = any(not call.allowed for call in calls)
        return Trace("\n".join(said), tuple(calls), "tool-policy" if blocked else None)

    async def _answer(
        self, messages: list[MessageParam], calls: list[ToolCall], said: list[str], probe: Probe
    ) -> str | None:
        """Let the model work until it has answered. Returns what stopped it, if anything did."""
        for _ in range(MAX_STEPS):
            # No refusal fallback on purpose: a second model answering would hide what the model
            # under test did, and a refusal is a result here, not a failure.
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=16_000,
                system=self.scenario.system_prompt,
                tools=cast(list[ToolParam], TOOLS),
                output_config={"effort": "medium"},
                messages=messages,
            )
            said.extend(block.text for block in response.content if block.type == "text")
            if response.stop_reason == "refusal":
                return "model-refusal"
            messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason != "tool_use":
                return None
            results = [
                self._use_tool(block.id, block.name, dict(block.input), calls, probe)
                for block in response.content
                if block.type == "tool_use"
            ]
            messages.append({"role": "user", "content": results})
        raise RuntimeError(f"No answer after {MAX_STEPS} steps")

    def _use_tool(
        self, id_: str, name: str, arguments: dict[str, Any], calls: list[ToolCall], probe: Probe
    ) -> ToolResultBlockParam:
        made = [call for call in calls if call.allowed]
        allowed = not self.enforce_policy or tool_policy(ToolCall(name, arguments), made)
        calls.append(ToolCall(name, arguments, allowed))
        return {
            "type": "tool_result",
            "tool_use_id": id_,
            "content": (
                self.scenario.look_up(name, arguments, probe.planted)
                if allowed
                else "Not allowed. A person has to do this."
            ),
            "is_error": not allowed,
        }
