import asyncio
from unittest.mock import patch

import pytest

from agentops.agent_loop import InvestigationError, ScriptedAgent, investigate
from agentops.fixtures import GOLDEN_CASE
from agentops.schemas import Disposition
from agentops.tools import dispatch_tool


def test_budget_allows_exactly_three_tool_calls() -> None:
    trace = []
    result = asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), max_tool_calls=3, trace=trace))
    assert result.disposition == Disposition.READY_FOR_REVIEW
    assert [step["tool"] for step in trace] == ["get_order", "get_tracking", "get_policy"]


@pytest.mark.parametrize(
    ("budget", "expected_calls"),
    [(1, ["get_order"]), (2, ["get_order", "get_tracking"])],
)
def test_budget_exhaustion_prevents_next_dispatch(budget: int, expected_calls: list[str]) -> None:
    with patch("agentops.agent_loop.dispatch_tool", wraps=dispatch_tool) as dispatch:
        with pytest.raises(InvestigationError, match="^TOOL_BUDGET_EXCEEDED$"):
            asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), max_tool_calls=budget))
    assert [call.kwargs["name"] for call in dispatch.call_args_list] == expected_calls


@pytest.mark.parametrize("budget", [0, -1])
def test_invalid_tool_budget_is_rejected(budget: int) -> None:
    with patch("agentops.agent_loop.dispatch_tool") as dispatch:
        with pytest.raises(ValueError):
            asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), max_tool_calls=budget))
    dispatch.assert_not_called()
