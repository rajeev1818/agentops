import asyncio
from unittest.mock import patch

import pytest

from agentops.agent_loop import InvestigationError, ScriptedAgent, investigate
from agentops.fixtures import GOLDEN_CASE
from agentops.provider import ProviderOutputError, ProviderRefusalError
from agentops.schemas import Disposition
from agentops.tools import dispatch_tool


class FailsOnCallsAgent(ScriptedAgent):
    def __init__(self, invalid_calls: set[int]) -> None:
        super().__init__()
        self.invalid_calls = invalid_calls
        self.history_lengths: list[int] = []

    async def next_response(self, history, *, max_output_tokens):
        self.history_lengths.append(len(history))
        if len(self.history_lengths) in self.invalid_calls:
            raise ProviderOutputError("invalid schema")
        return await super().next_response(history, max_output_tokens=max_output_tokens)


def test_invalid_output_once_recovers_without_tool_observation() -> None:
    agent = FailsOnCallsAgent({1})
    with patch("agentops.agent_loop.dispatch_tool", wraps=dispatch_tool) as dispatch:
        result = asyncio.run(investigate(GOLDEN_CASE, agent))

    assert result.disposition == Disposition.READY_FOR_REVIEW
    assert agent.history_lengths == [0, 0, 1, 2, 3]
    assert dispatch.call_count == 3


@pytest.mark.parametrize("invalid_calls", [{1, 2}, {1, 3}])
def test_second_invalid_output_stops_even_after_progress(invalid_calls: set[int]) -> None:
    agent = FailsOnCallsAgent(invalid_calls)
    with patch("agentops.agent_loop.dispatch_tool", wraps=dispatch_tool) as dispatch:
        with pytest.raises(InvestigationError, match="^INVALID_PROVIDER_OUTPUT$") as error:
            asyncio.run(investigate(GOLDEN_CASE, agent))

    assert isinstance(error.value.__cause__, ProviderOutputError)
    assert len(agent.history_lengths) == max(invalid_calls)
    assert dispatch.call_count == max(invalid_calls) - 2


def test_repair_consumes_a_model_turn() -> None:
    agent = FailsOnCallsAgent({1})
    with pytest.raises(InvestigationError, match="^TURN_LIMIT$"):
        asyncio.run(investigate(GOLDEN_CASE, agent, max_turns=4))
    assert agent.history_lengths == [0, 0, 1, 2]


def test_refusal_is_not_repaired() -> None:
    class RefusingAgent:
        calls = 0

        async def next_response(self, history, *, max_output_tokens):
            self.calls += 1
            raise ProviderRefusalError("refused")

    agent = RefusingAgent()
    with patch("agentops.agent_loop.dispatch_tool") as dispatch:
        with pytest.raises(InvestigationError, match="^PROVIDER_ERROR$"):
            asyncio.run(investigate(GOLDEN_CASE, agent))
    assert agent.calls == 1
    dispatch.assert_not_called()
