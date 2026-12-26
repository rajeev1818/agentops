# AgentOps

A synthetic support operations project for investigating delayed deliveries.
The CLI runs a bounded, read-only delayed-delivery investigation with a
scripted fake agent.

## Setup

Install Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv python install 3.12
uv sync --locked
uv run pytest -v
uv run agentops
uv run python evaluations/compare_slice.py
```

To install the optional OpenAI SDK and run its mocked adapter tests

```sh
uv sync --locked --extra openai
uv run --extra openai pytest -v
```

The classification adapter accepts an explicitly supplied SDK client and model
name. The CLI does not invoke it. Live calls require separate credentials and
authorization.

## Fixtures

Records live in `src/agentops/fixtures.py`. Two tenants share the display
reference ORD-1042. Their internal IDs and owners differ. The case uses a
fixed UTC clock so staleness remains reproducible. Expected outcomes are
written independently of future decision code.

## Limitations

The scripted agent handles the ORD-1042 fixture. The application checks the
staleness finding against observed tracking and policy records. Identity comes
from a trusted synthetic fixture binding. There is no live tool-calling model,
authentication service or business mutation. All data is synthetic.

The offline comparison uses one synthetic scenario family and an abstaining
direct baseline. It does not measure real model accuracy. For a short demo,
run the CLI, show its three call IDs and evidence references, then run
`uv run pytest tests/test_agent_loop.py -v`. A comparison report is in
`evaluations/slice_comparison.txt`.
