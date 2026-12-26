# AgentOps

A synthetic support operations project for investigating delayed deliveries.
The CLI uses a deterministic fake provider by default.

## Setup

Install Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv python install 3.12
uv sync --locked
uv run pytest -v
```

To install the optional OpenAI SDK and run its mocked adapter tests

```sh
uv sync --locked --extra openai
uv run --extra openai pytest -v
```

The adapter accepts an explicitly supplied SDK client and model name. The CLI
does not invoke it. Live calls require separate credentials and authorization.

## Fixtures

Records live in `src/agentops/fixtures.py`. Two tenants share the display
reference ORD-1042. Their internal IDs and owners differ. The case uses a
fixed UTC clock so staleness remains reproducible. Expected outcomes are
written independently of future decision code.

## Limitations

The fake provider recognizes one synthetic message. No live calls have been
verified. There is no authorization service, tool execution, or agent loop yet.
All data is synthetic.
The fixture records alone do not enforce access control.
