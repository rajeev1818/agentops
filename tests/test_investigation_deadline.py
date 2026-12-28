import asyncio
from unittest.mock import patch

import pytest

import agentops.agent_loop as agent_loop
from agentops.agent_loop import InvestigationError, ScriptedAgent, investigate
from agentops.fixtures import GOLDEN_CASE
from agentops.schemas import Disposition


class DelayedAgent(ScriptedAgent):
    def __init__(self, delay: float) -> None:
        super().__init__(GOLDEN_CASE.clock)
        self.delay = delay
        self.calls = 0

    async def next_response(self, history, *, max_output_tokens):
        self.calls += 1
        await asyncio.sleep(self.delay)
        return await super().next_response(history, max_output_tokens=max_output_tokens)


def test_generous_deadline_returns_recommendation() -> None:
    result = asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), deadline_seconds=2))
    assert result.disposition == Disposition.READY_FOR_REVIEW


def test_overall_deadline_interrupts_slow_provider() -> None:
    with pytest.raises(InvestigationError, match="^DEADLINE_EXCEEDED$"):
        asyncio.run(investigate(GOLDEN_CASE, DelayedAgent(0.5), deadline_seconds=0.02))


def test_deadline_accumulates_across_turns() -> None:
    provider = DelayedAgent(0.04)
    with pytest.raises(InvestigationError, match="^DEADLINE_EXCEEDED$"):
        asyncio.run(investigate(GOLDEN_CASE, provider, deadline_seconds=0.1))
    assert provider.calls < 4


def test_per_call_timeout_remains_distinct() -> None:
    original = agent_loop.request_with_timeout

    async def short_timeout(provider, history, timeout_seconds=10, *, max_output_tokens):
        return await original(provider, history, timeout_seconds=0.01, max_output_tokens=max_output_tokens)

    with patch("agentops.agent_loop.request_with_timeout", short_timeout):
        with pytest.raises(InvestigationError, match="^PROVIDER_TIMEOUT$"):
            asyncio.run(investigate(GOLDEN_CASE, DelayedAgent(0.1), deadline_seconds=2))


@pytest.mark.parametrize("deadline", [0, -1, float("nan"), float("inf"), float("-inf")])
def test_invalid_deadline_is_rejected(deadline: float) -> None:
    with pytest.raises(ValueError):
        asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), deadline_seconds=deadline))


def test_caller_cancellation_propagates() -> None:
    async def scenario() -> None:
        started = asyncio.Event()

        class WaitingAgent:
            async def next_response(self, history, *, max_output_tokens):
                started.set()
                await asyncio.sleep(60)

        task = asyncio.create_task(investigate(GOLDEN_CASE, WaitingAgent(), deadline_seconds=10))
        await asyncio.wait_for(started.wait(), timeout=1)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(scenario())
