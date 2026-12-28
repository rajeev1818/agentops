import asyncio

import pytest

from agentops.agent_loop import (
    AgentResponse,
    InvestigationError,
    ScriptedAgent,
    ToolRequest,
    request_with_timeout,
)


class SlowAgent:
    def __init__(self, delay: float) -> None:
        self.delay = delay

    async def next_response(self, history, *, max_output_tokens):
        await asyncio.sleep(self.delay)
        return AgentResponse(ToolRequest("call-slow", "get_order", {"order_reference": "ORD-1042"}))


def test_request_with_timeout_returns_success() -> None:
    result = asyncio.run(request_with_timeout(ScriptedAgent(), (), timeout_seconds=1, max_output_tokens=500))
    assert isinstance(result, AgentResponse)
    assert isinstance(result.response, ToolRequest)
    assert result.response.name == "get_order"


def test_request_with_timeout_translates_timeout() -> None:
    with pytest.raises(InvestigationError, match="^PROVIDER_TIMEOUT$"):
        asyncio.run(request_with_timeout(SlowAgent(0.1), (), timeout_seconds=0.01, max_output_tokens=500))


def test_request_with_timeout_propagates_cancellation() -> None:
    async def scenario() -> None:
        started = asyncio.Event()

        class WaitingAgent:
            async def next_response(self, history, *, max_output_tokens):
                started.set()
                await asyncio.sleep(60)

        task = asyncio.create_task(request_with_timeout(WaitingAgent(), (), timeout_seconds=10, max_output_tokens=500))
        await asyncio.sleep(0)
        if task.done():
            await task
        assert started.is_set()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(scenario())
