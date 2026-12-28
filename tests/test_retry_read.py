import asyncio
from unittest.mock import patch

import pytest

from agentops.agent_loop import TransientReadError, retry_read


def test_read_succeeds_without_retry() -> None:
    calls = 0

    async def read():
        nonlocal calls
        calls += 1
        return "IN_TRANSIT"

    assert asyncio.run(retry_read(read, delay_seconds=0.001)) == "IN_TRANSIT"
    assert calls == 1


def test_transient_failure_then_success() -> None:
    calls = 0

    async def read():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TransientReadError("temporary")
        return "IN_TRANSIT"

    assert asyncio.run(retry_read(read, max_attempts=2, delay_seconds=0.001)) == "IN_TRANSIT"
    assert calls == 2


@pytest.mark.parametrize("attempts", [1, 2, 3])
def test_transient_failure_raises_after_last_attempt(attempts: int) -> None:
    calls = 0

    async def read():
        nonlocal calls
        calls += 1
        raise TransientReadError("temporary")

    with pytest.raises(TransientReadError, match="temporary"):
        asyncio.run(retry_read(read, max_attempts=attempts, delay_seconds=0.001))
    assert calls == attempts


def test_permanent_failure_is_not_retried() -> None:
    calls = 0

    async def read():
        nonlocal calls
        calls += 1
        raise ValueError("invalid arguments")

    with pytest.raises(ValueError, match="invalid arguments"):
        asyncio.run(retry_read(read, delay_seconds=0.001))
    assert calls == 1


@pytest.mark.parametrize("attempts", [0, -1, 1.5, float("nan"), True])
def test_invalid_attempt_count_never_calls_read(attempts: object) -> None:
    calls = 0

    async def read():
        nonlocal calls
        calls += 1

    with pytest.raises(ValueError):
        asyncio.run(retry_read(read, max_attempts=attempts, delay_seconds=0.001))
    assert calls == 0


@pytest.mark.parametrize("delay", [-1, float("nan"), float("inf")])
def test_invalid_delay_is_rejected(delay: float) -> None:
    async def read():
        return "ok"

    with pytest.raises(ValueError):
        asyncio.run(retry_read(read, delay_seconds=delay))


def test_zero_delay_is_allowed() -> None:
    async def read():
        return "ok"

    assert asyncio.run(retry_read(read, delay_seconds=0)) == "ok"


@pytest.mark.parametrize("hint", [-1, float("nan"), float("inf"), True, "2"])
def test_invalid_retry_hint_is_rejected(hint) -> None:
    with pytest.raises(ValueError, match="retry_after_seconds"):
        TransientReadError("temporary", retry_after_seconds=hint)


@pytest.mark.parametrize(("hint", "expected_delay"), [(None, 0.1), (0, 0.1), (0.05, 0.1), (2, 2)])
def test_retry_uses_at_least_default_and_respects_hint(hint, expected_delay) -> None:
    calls = 0
    delays = []

    async def read():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TransientReadError("temporary", retry_after_seconds=hint)
        return "ok"

    async def sleep(delay):
        delays.append(delay)

    with patch("agentops.agent_loop.asyncio.sleep", sleep):
        assert asyncio.run(retry_read(read, delay_seconds=0.1)) == "ok"
    assert delays == [expected_delay]
    assert calls == 2


def test_last_attempt_does_not_sleep_even_with_hint() -> None:
    async def read():
        raise TransientReadError("temporary", retry_after_seconds=2)

    with patch("agentops.agent_loop.asyncio.sleep") as sleep:
        with pytest.raises(TransientReadError):
            asyncio.run(retry_read(read, max_attempts=1))
    sleep.assert_not_called()


@pytest.mark.parametrize("jitter", [-1, float("nan"), float("inf"), True, None, "0.2"])
def test_invalid_jitter_never_calls_read(jitter) -> None:
    calls = 0

    async def read():
        nonlocal calls
        calls += 1

    with pytest.raises(ValueError, match="jitter_seconds"):
        asyncio.run(retry_read(read, jitter_seconds=jitter))
    assert calls == 0


@pytest.mark.parametrize(("hint", "expected"), [(None, 0.25), (2, 2.15)])
def test_jitter_is_added_with_or_without_hint(hint, expected) -> None:
    calls = 0
    delays = []

    async def read():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TransientReadError("temporary", retry_after_seconds=hint)
        return "ok"

    async def sleep(delay):
        delays.append(delay)

    with (
        patch("agentops.agent_loop.random.uniform", return_value=0.15) as uniform,
        patch("agentops.agent_loop.asyncio.sleep", sleep),
    ):
        assert asyncio.run(retry_read(read, delay_seconds=0.1, jitter_seconds=0.2)) == "ok"
    uniform.assert_called_once_with(0, 0.2)
    assert delays == pytest.approx([expected])


def test_zero_jitter_preserves_base_delay() -> None:
    calls = 0
    delays = []

    async def read():
        nonlocal calls
        calls += 1
        if calls == 1:
            raise TransientReadError("temporary", retry_after_seconds=2)
        return "ok"

    async def sleep(delay):
        delays.append(delay)

    with patch("agentops.agent_loop.asyncio.sleep", sleep):
        assert asyncio.run(retry_read(read, jitter_seconds=0)) == "ok"
    assert delays == [2]


def test_cancellation_during_delay_prevents_retry() -> None:
    async def scenario() -> None:
        calls = 0
        sleeping = asyncio.Event()

        async def read():
            nonlocal calls
            calls += 1
            raise TransientReadError("temporary")

        async def waiting_sleep(delay):
            sleeping.set()
            await asyncio.Event().wait()

        with patch("agentops.agent_loop.asyncio.sleep", waiting_sleep):
            task = asyncio.create_task(retry_read(read, delay_seconds=0.1))
            await asyncio.wait_for(sleeping.wait(), timeout=1)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert calls == 1

    asyncio.run(scenario())
