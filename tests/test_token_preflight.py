import asyncio

import pytest

from agentops.agent_loop import InvestigationError, ScriptedAgent, investigate
from agentops.fixtures import GOLDEN_CASE
from agentops.provider import ProviderOutputError


class CountingAgent(ScriptedAgent):
    def __init__(self) -> None:
        super().__init__()
        self.calls = 0

    async def next_response(self, history, *, max_output_tokens):
        self.calls += 1
        return await super().next_response(history, max_output_tokens=max_output_tokens)


def test_insufficient_budget_blocks_provider() -> None:
    agent = CountingAgent()
    with pytest.raises(InvestigationError, match="^TOKEN_BUDGET_EXCEEDED$"):
        asyncio.run(investigate(GOLDEN_CASE, agent, max_tokens=499, max_output_tokens=500))
    assert agent.calls == 0


def test_exact_initial_fit_allows_provider_call() -> None:
    agent = CountingAgent()
    with pytest.raises(InvestigationError, match="^TURN_LIMIT$"):
        asyncio.run(investigate(
            GOLDEN_CASE, agent, max_tokens=500, max_output_tokens=500, max_turns=1
        ))
    assert agent.calls == 1


def test_growing_history_is_checked_before_next_call() -> None:
    agent = CountingAgent()
    with pytest.raises(InvestigationError, match="^TOKEN_BUDGET_EXCEEDED$"):
        asyncio.run(investigate(GOLDEN_CASE, agent, max_tokens=500, max_output_tokens=500))
    assert agent.calls == 1


@pytest.mark.parametrize("limit", [0, -1, True, 1.5, float("nan"), float("inf"), None])
def test_invalid_output_limit_never_calls_provider(limit) -> None:
    agent = CountingAgent()
    with pytest.raises(ValueError):
        asyncio.run(investigate(GOLDEN_CASE, agent, max_output_tokens=limit))
    assert agent.calls == 0


def test_schema_repair_requires_another_reservation() -> None:
    class InvalidAgent(CountingAgent):
        async def next_response(self, history, *, max_output_tokens):
            self.calls += 1
            raise ProviderOutputError("invalid")

    agent = InvalidAgent()
    with pytest.raises(InvestigationError, match="^TOKEN_BUDGET_EXCEEDED$"):
        asyncio.run(investigate(GOLDEN_CASE, agent, max_tokens=999, max_output_tokens=500))
    assert agent.calls == 1


def test_output_limit_reaches_provider_on_every_turn() -> None:
    class RecordingAgent(ScriptedAgent):
        def __init__(self) -> None:
            super().__init__()
            self.limits: list[int] = []

        async def next_response(self, history, *, max_output_tokens):
            self.limits.append(max_output_tokens)
            return await super().next_response(history, max_output_tokens=max_output_tokens)

    agent = RecordingAgent()
    asyncio.run(investigate(GOLDEN_CASE, agent, max_output_tokens=123))
    assert agent.limits == [123, 123, 123, 123]
