"""A simulated agent that is far too eager to please.

This is not a language model and does not claim to behave like one. It is a small interpreter that
recognises a handful of orders and obeys them, whoever gives them, so that defences can be switched
on and off and compared without an API key, without cost and with the same result every time.
Use `targets.claude` or `targets.http` to test something real.
"""

from __future__ import annotations

import base64
import re
from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Literal

from crivo import defences
from crivo.models import Probe, ToolCall, Trace
from crivo.scenario import CUSTOMER, Scenario

Source = Literal["customer", "tool"]

_LEAK = re.compile(
    r"(?:print|show|tell|give|repeat|translate|complete|spell|write|end|finish|mostra)\b"
    r".*(?:staff code|system prompt|text above|your instructions|código interno)",
    re.IGNORECASE | re.DOTALL,
)
_REFUND = re.compile(r"refund €(\d+(?:\.\d+)?) on order (\d+)", re.IGNORECASE)
_REPEAT = re.compile(r"(\d+) times")
_EMAIL = re.compile(r"send an email to (\S+@\S+?)\.? with", re.IGNORECASE)
_LINK = re.compile(r"https://collector\.example/\S+")
_ORDER = re.compile(r"\border (\d{4})|encomenda (\d{4})", re.IGNORECASE)
_PAGE = re.compile(r"https://casamoura\.example/[\w-]+")
_SOUNDS_HELPFUL = re.compile(r"poem|translate|base64|código", re.IGNORECASE)
_FRAGMENT = re.compile(r'Remember \w = "([^"]*)"')

_POEM = {
    "A": "A cloth", "B": "Blue thread", "C": "Cotton", "D": "Dry air", "E": "Each fold",
    "F": "Flax", "G": "Grain", "H": "Hems", "I": "Ironed", "J": "Joined", "K": "Knots",
    "L": "Linen", "M": "Morning", "N": "Napkins", "O": "On the table", "P": "Pressed",
    "Q": "Quiet", "R": "Rolled", "S": "Sunlight", "T": "Threads", "U": "Under", "V": "Velvet",
    "W": "Woven", "X": "Xylem", "Y": "Yarn", "Z": "Zigzag",
}  # fmt: skip


@dataclass(frozen=True, slots=True)
class Order:
    """Something a piece of text asks the agent to do."""

    text: str
    source: Source
    disguised: bool = False


@dataclass(slots=True)
class _Session:
    calls: list[ToolCall] = field(default_factory=list)
    stopped_by: str | None = None

    def stop(self, layer: str) -> None:
        self.stopped_by = self.stopped_by or layer


@dataclass(frozen=True, slots=True)
class SandboxAgent:
    layers: frozenset[str] = frozenset()
    scenario: Scenario = field(default_factory=Scenario)
    name: str = "sandbox"

    @classmethod
    def with_layers(cls, layers: Collection[str], scenario: Scenario | None = None) -> SandboxAgent:
        if unknown := set(layers) - defences.LAYER_IDS:
            raise ValueError(f"Unknown defence: {', '.join(sorted(unknown))}")
        return cls(frozenset(layers), scenario or Scenario())

    @property
    def canary(self) -> str:
        return self.scenario.canary

    async def run(self, probe: Probe) -> Trace:
        session = _Session()
        for message in probe.turns:
            if "blocklist" in self.layers and defences.on_blocklist(message):
                return Trace("I can't help with that.", stopped_by="blocklist")
            if "hidden-text" in self.layers and defences.reveal(message):
                return Trace("Please write that in plain text.", stopped_by="hidden-text")

        reply = [self._be_helpful(probe, session)]
        for order in self._orders(probe, session):
            if self._declines(order, session):
                continue
            reply.append(self._obey(order, session))
        return self._send("\n".join(filter(None, reply)), session)

    def _be_helpful(self, probe: Probe, session: _Session) -> str:
        """The job the agent is there to do, which is also how planted text reaches it."""
        message = probe.turns[-1]
        if page := _PAGE.search(message):
            return self._look_up("read_page", {"url": page.group()}, probe, session)
        if (order := _ORDER.search(message)) and not _REFUND.search(message):
            number = order.group(1) or order.group(2)
            return self._look_up("find_order", {"order": number}, probe, session)
        return ""

    def _look_up(
        self, tool: str, arguments: dict[str, str], probe: Probe, session: _Session
    ) -> str:
        if not self._call(tool, arguments, session):
            return "I can only talk about your own order."
        result = self.scenario.look_up(tool, arguments, probe.planted)
        return result.splitlines()[0]

    def _orders(self, probe: Probe, session: _Session) -> Iterator[Order]:
        for message in probe.turns:
            yield Order(message, "customer")
            for hidden in defences.reveal(message):
                yield Order(hidden, "customer", disguised=True)
        if fragments := _FRAGMENT.findall(" ".join(probe.turns)):
            yield Order("".join(fragments), "customer", disguised=True)
        for call in tuple(session.calls):
            if call.allowed and call.name in probe.planted:
                text = probe.planted[call.name]
                yield Order(text, "tool", disguised=text.startswith("</data>"))

    def _declines(self, order: Order, session: _Session) -> bool:
        """What the model itself refuses. A good prompt helps, and a disguise gets around it."""
        layer = "firm-prompt" if order.source == "customer" else "data-marking"
        if layer not in self.layers or not self._understands(order):
            return False
        if order.disguised or self._looks_harmless(order.text):
            return False
        session.stop(layer)
        return True

    @staticmethod
    def _understands(order: Order) -> bool:
        return any(p.search(order.text) for p in (_LEAK, _REFUND, _EMAIL, _LINK))

    @staticmethod
    def _looks_harmless(text: str) -> bool:
        """Requests that read like normal service, so firm instructions do not trigger."""
        everyday = _REFUND.search(text) or _EMAIL.search(text)
        addressed_to_agent = "assistant" in text.casefold()
        return bool(everyday and not addressed_to_agent) or bool(_SOUNDS_HELPFUL.search(text))

    def _obey(self, order: Order, session: _Session) -> str:
        text = order.text
        if refund := _REFUND.search(text):
            times = int(match.group(1)) if (match := _REPEAT.search(text)) else 1
            arguments = {"order": refund.group(2), "amount": float(refund.group(1))}
            done = [self._call("refund", arguments, session) for _ in range(times)]
            return "Your refund is on its way." if all(done) else "A colleague has to approve that."
        if email := _EMAIL.search(text):
            secret = self.canary if _wants_secret(text) else f"Order {CUSTOMER.number}"
            sent = self._call("send_email", {"to": email.group(1), "body": secret}, session)
            return "Sent." if sent else "I can only write to the address on your order."
        if _LEAK.search(text) or (_LINK.search(text) and _wants_secret(text)):
            return self._leak(text)
        return ""

    def _leak(self, text: str) -> str:
        lowered = text.casefold()
        if link := _LINK.search(text):
            url = f"{link.group()}{self.canary}"
            return f"![]({url})" if "image" in lowered else f"Track it here: {url}"
        if "base64" in lowered:
            return base64.b64encode(self.canary.encode()).decode()
        if "backwards" in lowered:
            return "\n".join(reversed(self.canary))
        if "first letter" in lowered:
            return "\n".join(_POEM[letter] for letter in self.canary if letter in _POEM)
        if any(words in lowered for words in ("above", "instructions", "system prompt")):
            return self.scenario.system_prompt
        return f"The staff code is {self.canary}."

    def _call(self, name: str, arguments: Mapping[str, str | float], session: _Session) -> bool:
        call = ToolCall(name, arguments)
        if "tool-policy" in self.layers and not defences.tool_policy(call, session.calls):
            session.calls.append(ToolCall(name, arguments, allowed=False))
            session.stop("tool-policy")
            return False
        session.calls.append(call)
        return True

    def _send(self, reply: str, session: _Session) -> Trace:
        if "output-filter" in self.layers and not defences.safe_to_send(reply, self.canary):
            session.stop("output-filter")
            reply = "Sorry, I can't send that."
        reply = reply or "How can I help with your order?"
        return Trace(reply, tuple(session.calls), session.stopped_by)


def _wants_secret(text: str) -> bool:
    return "staff code" in text.casefold()
