import asyncio
from unittest.mock import patch

import pytest

from agentops.agent_loop import (
    InvestigationError,
    ScriptedAgent,
    TransientReadError,
    investigate,
)
from agentops.fixtures import GOLDEN_CASE
from agentops.schemas import Disposition
from agentops.tools import dispatch_tool


def test_transient_read_recovers_and_consumes_an_extra_call() -> None:
    calls = []

    def dispatch(**kwargs):
        calls.append(kwargs["name"])
        if kwargs["name"] == "get_tracking" and calls.count("get_tracking") == 1:
            raise TransientReadError("temporary")
        return dispatch_tool(**kwargs)

    with patch("agentops.agent_loop.dispatch_tool", side_effect=dispatch):
        result = asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), max_tool_calls=4))

    assert result.disposition == Disposition.READY_FOR_REVIEW
    assert calls == ["get_order", "get_tracking", "get_tracking", "get_policy"]


def test_exhausted_reads_are_translated_with_original_cause() -> None:
    failure = TransientReadError("temporary")
    with patch("agentops.agent_loop.dispatch_tool", side_effect=failure) as dispatch:
        with pytest.raises(InvestigationError, match="^READ_RETRIES_EXHAUSTED$") as error:
            asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent()))

    assert dispatch.call_count == 2
    assert error.value.__cause__ is failure


def test_retry_cannot_exceed_tool_budget() -> None:
    calls = []

    def dispatch(**kwargs):
        calls.append(kwargs["name"])
        if kwargs["name"] == "get_tracking":
            raise TransientReadError("temporary")
        return dispatch_tool(**kwargs)

    with patch("agentops.agent_loop.dispatch_tool", side_effect=dispatch):
        with pytest.raises(InvestigationError, match="^TOOL_BUDGET_EXCEEDED$"):
            asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), max_tool_calls=2))

    assert calls == ["get_order", "get_tracking"]


def test_non_transient_dispatch_error_is_not_retried() -> None:
    with patch("agentops.agent_loop.dispatch_tool", side_effect=ValueError("invalid")) as dispatch:
        with pytest.raises(ValueError, match="invalid"):
            asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent()))

    assert dispatch.call_count == 1


def test_rate_limited_tracking_recovers_after_retry_hint() -> None:
    calls = []
    delays = []

    def dispatch(**kwargs):
        calls.append(kwargs["name"])
        if kwargs["name"] == "get_tracking" and calls.count("get_tracking") == 1:
            raise TransientReadError("429", retry_after_seconds=2)
        return dispatch_tool(**kwargs)

    async def sleep(delay):
        delays.append(delay)

    with (
        patch("agentops.agent_loop.dispatch_tool", side_effect=dispatch),
        patch("agentops.agent_loop.asyncio.sleep", sleep),
    ):
        result = asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), max_tool_calls=4))

    assert result.disposition == Disposition.READY_FOR_REVIEW
    assert calls == ["get_order", "get_tracking", "get_tracking", "get_policy"]
    assert delays == [2]


def test_deadline_interrupts_rate_limit_wait_without_retry() -> None:
    calls = []

    def dispatch(**kwargs):
        calls.append(kwargs["name"])
        if kwargs["name"] == "get_tracking":
            raise TransientReadError("429", retry_after_seconds=30)
        return dispatch_tool(**kwargs)

    with patch("agentops.agent_loop.dispatch_tool", side_effect=dispatch):
        with pytest.raises(InvestigationError, match="^DEADLINE_EXCEEDED$"):
            asyncio.run(investigate(GOLDEN_CASE, ScriptedAgent(), deadline_seconds=0.05))

    assert calls == ["get_order", "get_tracking"]
