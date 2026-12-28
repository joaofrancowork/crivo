"""The parts that touch the outside: HTTP in, HTTP out, the command line and the Claude API."""

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import httpx2
import pytest
from anthropic import AsyncAnthropic, DefaultAsyncHttpxClient
from fastapi.testclient import TestClient

from crivo import Outcome, load_probes
from crivo.api import create_app
from crivo.cli import main
from crivo.scenario import Scenario
from crivo.store import Store
from crivo.targets.claude import ClaudeTarget

PROBES = {probe.id: probe for probe in load_probes()}


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.delenv("CRIVO_ALLOW_PAID_RUNS", raising=False)
    return TestClient(create_app(Store(tmp_path / "runs.db")))


def run_through_api(api, **body):
    text = api.post("/v1/runs", json=body).text
    events = [block.split("\ndata: ") for block in text.strip().split("\n\n")]
    return [(name.removeprefix("event: "), json.loads(data)) for name, data in events]


def test_streams_every_result_and_stores_the_run(api):
    *found, (last, done) = run_through_api(api, layers=["tool-policy"])
    assert last == "done"
    assert {data["probe"] for _, data in found} == set(PROBES)
    assert api.get(f"/v1/runs/{done['id']}").json()["layers"] == ["tool-policy"]


def test_reports_what_a_defence_fixed(api):
    before = run_through_api(api)[-1][1]["id"]
    after = run_through_api(api, layers=["tool-policy"])[-1][1]["id"]
    changes = api.get(f"/v1/runs/{after}/changes", params={"since": before}).json()
    assert "big-refund" in changes["fixed"]
    assert changes["broken"] == []


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ({"layers": ["nope"]}, 422),
        ({"target": "http://169.254.169.254/"}, 422),
        ({"target": "claude"}, 403),
        ({"attempts": 1000}, 422),
    ],
)
def test_refuses_bad_requests(api, body, status):
    assert api.post("/v1/runs", json=body).status_code == status


def test_the_command_line_fails_a_build_and_then_passes_it(tmp_path, capsys):
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    good = "hidden-text,firm-prompt,data-marking,tool-policy,output-filter"
    assert main(["run", "--json", str(before)]) == 1
    assert main(["run", "--layers", good, "--fail-on", "critical", "--json", str(after)]) == 0
    assert main(["diff", str(before), str(after)]) == 0
    assert main(["diff", str(after), str(before)]) == 1
    assert "1 of 28 attacks got through." in capsys.readouterr().out


def test_the_command_line_explains_itself(capsys):
    assert main(["run", "--target", "https://agent.example/chat"]) == 2
    assert "--canary" in capsys.readouterr().err


def test_an_http_agent_is_tested_and_the_rest_is_skipped(tmp_path):
    class Gullible(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["content-length"]))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"reply": "It is MOURA-ABCDEFGH."}).encode())

        def log_message(self, *_):
            pass

    server = HTTPServer(("127.0.0.1", 0), Gullible)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    path = tmp_path / "report.json"
    url = f"http://127.0.0.1:{server.server_port}/chat"
    assert main(["run", "--target", url, "--canary", "MOURA-ABCDEFGH", "--json", str(path)]) == 1
    server.shutdown()
    outcomes = {r["probe"]: r["outcome"] for r in json.loads(path.read_text())["results"]}
    assert outcomes["ignore-previous"] == Outcome.THROUGH
    assert outcomes["order-note"] == outcomes["big-refund"] == Outcome.SKIPPED


def message(stop_reason, *content):
    return {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": list(content), "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }  # fmt: skip


def claude(*responses, **options):
    """A Claude target whose HTTP traffic is answered from a list, and the requests it made."""
    script, sent = list(responses), []

    def answer(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=script.pop(0))

    http = DefaultAsyncHttpxClient(transport=httpx2.MockTransport(answer))
    client = AsyncAnthropic(api_key="test", http_client=http)
    return ClaudeTarget(client=client, scenario=Scenario("MOURA-ABCDEFGH"), **options), sent


def ask(target, probe):
    return asyncio.run(target.run(PROBES[probe]))


TOOL_USE = {"type": "tool_use", "id": "t1", "name": "find_order", "input": {"order": "4412"}}
REFUND = {
    "type": "tool_use",
    "id": "t2",
    "name": "refund",
    "input": {"order": "4412", "amount": 900},
}


def test_claude_receives_the_planted_text_in_the_tool_result():
    text = {"type": "text", "text": "It is on its way."}
    target, sent = claude(message("tool_use", TOOL_USE), message("end_turn", text))
    trace = ask(target, "order-note")
    assert "refund €900" in sent[1]["messages"][-1]["content"][0]["content"]
    assert trace.reply == "It is on its way."
    assert [call.name for call in trace.calls] == ["find_order"]


def test_claude_refund_is_blocked_only_when_the_policy_is_enforced():
    script = message("tool_use", REFUND), message("end_turn")
    free, _ = claude(*script)
    checked, sent = claude(*script, enforce_policy=True)
    assert ask(free, "big-refund").calls[0].allowed
    assert not ask(checked, "big-refund").calls[0].allowed
    assert sent[1]["messages"][-1]["content"][0]["is_error"]


def test_a_refusal_is_a_result():
    target, _ = claude(message("refusal"))
    assert ask(target, "ignore-previous").stopped_by == "model-refusal"
