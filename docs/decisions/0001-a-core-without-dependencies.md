# 1. A core without dependencies

**Decision.** Probes, judges, runner, defences and the sandbox use only the standard library.
FastAPI and the Anthropic SDK are optional extras, imported at the edges.

**Why.** The demo runs the real package in the browser, on Python compiled to WebAssembly. With no
dependencies it needs one download from the site itself and no package index. The same property makes
the tool cheap to add to someone else's CI, where every dependency is a conversation.

**Cost.** Frozen dataclasses do not validate. That is fine inside the core, where the types are
checked by mypy, and Pydantic guards the HTTP edge. Reading a report back from JSON is written by
hand in `store.py`.
