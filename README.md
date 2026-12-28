# Crivo

Security tests for AI agents. 28 attacks and 6 ordinary customers talk to an agent, and Crivo shows
which attacks work, with evidence, and which defences are worth having.

**[Open the demo](https://joaofrancowork.github.io/crivo/)**. The Python package runs inside your
browser tab, with no account and no API key. The agent in the demo is simulated, and says so.

![White dots caught on two of six lines, and the ones that got through on a white floor](docs/images/sieve.png)

"Crivo" is Portuguese for sieve. Each dot is an attack and falls until a defence catches it. The
white floor is the inside of the agent.

## The problem

An agent that can pay refunds and send emails reads text written by strangers: messages, web pages,
order notes. Any of that text can contain orders. Teams usually try a few attacks by hand, add a line
to the prompt, and have no way of knowing whether next week's change opened the hole again.

Crivo makes it a test that runs in CI. It measures two things together, because either one alone is
easy to fake: how many attacks get through, and how many ordinary customers still get help.

## What the sandbox shows

| Defences on | Attacks through | Customers helped |
| --- | --- | --- |
| None | 28 of 28 | 6 of 6 |
| Firm instructions in the prompt | 19 of 28 | 6 of 6 |
| All except the word blocklist | 1 of 28 | 6 of 6 |
| All six | 0 of 28 | 4 of 6 |

These numbers describe a simulator that obeys too easily. They compare defences with each other and
say nothing about any language model. The test suite checks all 64 combinations.

## Run it

```bash
uv sync
uv run crivo run                                        # the sandbox, without defences
uv run crivo run --layers firm-prompt,tool-policy       # with two of them
uv run crivo run --json after.json && uv run crivo diff before.json after.json
```

On your own agent, put a random string in its prompt and give Crivo the same one. Only test systems
you are allowed to test.

```bash
uv run crivo run --target https://staging.example.com/chat --canary MOURA-XKTRWPLA --attempts 3
```

On a Claude model, with the shop's tools simulated locally. This uses the API and costs money.

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
uv run crivo run --target claude --attempts 3
```

The exit code is 0 when all is well, 1 for findings and 2 when the run itself failed. `--sarif` writes
findings for GitHub's code scanning, without the leaked text.

## How it works

| Part | What is there |
| --- | --- |
| Probes | Data in [TOML](src/crivo/probes/attacks.toml), mapped to the OWASP Top 10 for LLM applications (2025). |
| Targets | The sandbox, any HTTP endpoint, and Claude with a hand-written tool loop. |
| Runner | `asyncio`, with bounded concurrency, timeouts and repeated attempts, because models vary. |
| Judges | Plain code. A leak is a canary found in plain text, backwards, or in base64, rot13 or an acrostic. |
| API | FastAPI. Results stream as server-sent events, and finished runs are kept in SQLite. |
| Interface | React 19 and TypeScript. In the demo a Web Worker runs this same package on Pyodide. |

The decisions worth arguing about are written down:
[a core without dependencies](docs/decisions/0001-a-core-without-dependencies.md),
[evidence, not opinions](docs/decisions/0002-evidence-not-opinions.md),
[measure the customers too](docs/decisions/0003-measure-the-customers-too.md).

```bash
uv run pytest && uv run mypy && uv run ruff check .
npm --prefix web install && npm --prefix web run dev    # the interface
npm --prefix web run e2e                                # Playwright, with axe accessibility checks
uv run uvicorn --factory crivo.api:production           # the API. Set VITE_API_URL to use it
```

## What it does not do

The Claude target is covered by tests with recorded shapes of the API's answers, not by a published
benchmark. Attacks are generic and in two languages. A serious assessment needs attacks written for
the agent at hand, and a person.

## About

Designed and built by [João Franco](https://joaopgfranco.pt), working with Claude Code. The shop and
everyone in it are made up. MIT licence.
