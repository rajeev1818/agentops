import asyncio
from unittest.mock import patch

import pytest

from agentops.agent_loop import (
    AgentResponse,
    InvestigationError,
    ScriptedAgent,
    TokenUsage,
    investigate,
)
from agentops.fixtures import GOLDEN_CASE
from agentops.schemas import Disposition


class ReportingAgent(ScriptedAgent):
    def __init__(self, usage: TokenUsage | None, report_on_turn: int | None = None):
        super().__init__()
        self.usage = usage
        self.report_on_turn = report_on_turn

    async def next_response(self, history, *, max_output_tokens):
        result = await super().next_response(history, max_output_tokens=max_output_tokens)
        usage = self.usage if self.report_on_turn in (None, len(history)) else None
        return AgentResponse(result.response, usage)


def test_reported_usage_releases_capacity_for_later_calls() -> None:
    # Isolate accounting from the history estimator.
    with patch("agentops.agent_loop.estimate_input_tokens", return_value=0):
        result = asyncio.run(investigate(
            GOLDEN_CASE, ReportingAgent(TokenUsage(0, 100)),
            max_tokens=800, max_output_tokens=500,
        ))
    assert result.disposition == Disposition.READY_FOR_REVIEW


def test_metrics_distinguish_reported_usage_and_reservations() -> None:
    metrics = {}
    with patch("agentops.agent_loop.estimate_input_tokens", return_value=0):
        asyncio.run(investigate(
            GOLDEN_CASE, ReportingAgent(TokenUsage(10, 20), report_on_turn=0),
            max_tokens=5000, max_output_tokens=500, metrics=metrics,
        ))
    assert metrics["model_calls"] == 4
    assert metrics["calls_without_usage"] == 3
    assert metrics["reported_tokens"] == 30
    assert metrics["reserved_tokens"] == 1500
    assert metrics["max_tokens"] == 5000
    assert metrics["provider"] == "ReportingAgent"


def test_failed_call_metrics_keep_unknown_reservation() -> None:
    from agentops.provider import ProviderRequestError

    class FailingAgent:
        async def next_response(self, history, *, max_output_tokens):
            raise ProviderRequestError("private detail")

    metrics = {}
    with pytest.raises(InvestigationError, match="^PROVIDER_ERROR$"):
        asyncio.run(investigate(GOLDEN_CASE, FailingAgent(), metrics=metrics))
    assert metrics["model_calls"] == 1
    assert metrics["calls_without_usage"] == 1
    assert metrics["reported_tokens"] == 0
    assert metrics["reserved_tokens"] == 500
    assert "private detail" not in str(metrics)


def test_unknown_usage_keeps_reservation() -> None:
    with patch("agentops.agent_loop.estimate_input_tokens", return_value=0):
        with pytest.raises(InvestigationError, match="^TOKEN_BUDGET_EXCEEDED$"):
            asyncio.run(investigate(
                GOLDEN_CASE, ReportingAgent(None), max_tokens=800, max_output_tokens=500
            ))


@pytest.mark.parametrize("turn", [0, 3])
def test_reported_overrun_stops_before_tool_or_final_result(turn: int) -> None:
    from agentops.tools import dispatch_tool

    with (
        patch("agentops.agent_loop.estimate_input_tokens", return_value=0),
        patch("agentops.agent_loop.dispatch_tool", wraps=dispatch_tool) as dispatch,
    ):
        with pytest.raises(InvestigationError, match="^TOKEN_BUDGET_EXCEEDED$"):
            asyncio.run(investigate(
                GOLDEN_CASE, ReportingAgent(TokenUsage(2100, 1), report_on_turn=turn),
                max_tokens=2000, max_output_tokens=500,
            ))
    assert dispatch.call_count == turn
