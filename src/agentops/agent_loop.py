"""Agent investigation loop. Implement this module for AO-004."""

from dataclasses import dataclass
from copy import deepcopy
from typing import Protocol
from datetime import datetime, timedelta
import re
import math
from agentops.fixtures import GOLDEN_CASE, GoldenCase, CUSTOMERS
from agentops.provider import ProviderError, ProviderOutputError
from agentops.schemas import (
    Action, Disposition, Finding, FindingCode, Intent, Recommendation,
)
from agentops.tools import dispatch_tool
from agentops.token_budget import TokenBudget
import asyncio
from dataclasses import asdict
import json
import random

@dataclass(frozen=True)
class ToolRequest:
    """A request to a tool."""

    call_id: str
    name: str
    arguments: dict

@dataclass(frozen=True)
class ToolObservation:
    request: ToolRequest
    response: dict

@dataclass(frozen=True)
class TokenUsage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class AgentResponse:
    response: ToolRequest | Recommendation
    usage: TokenUsage | None = None


class TransientReadError(Exception):
    """A temporary failure during a read-only operation."""
    def __init__(
        self,
        message: str,
        retry_after_seconds: float | None = None,
    ):
        if retry_after_seconds is not None and (
            type(retry_after_seconds) not in (int, float)
            or not math.isfinite(retry_after_seconds)
            or retry_after_seconds < 0
        ):
            raise ValueError("retry_after_seconds must be finite and non-negative")
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds

class AgentProvider(Protocol):
    """A provider of agent services."""

    async def next_response(self, history: tuple[ToolObservation, ...], *,
    max_output_tokens: int,) -> AgentResponse:
        """Return the next tool request or recommendation based on the history of observations."""
        ...


class ScriptedAgent:
    def __init__(self, clock: datetime = GOLDEN_CASE.clock) -> None:
        self.clock = clock

    async def next_response(self, history: tuple[ToolObservation, ...], *,
    max_output_tokens: int,) -> AgentResponse:
        """Return the next tool request or recommendation based on the history of observations."""
        if not history:
            return AgentResponse(
                response=ToolRequest(call_id="call-1", name="get_order", arguments={"order_reference": "ORD-1042"}),
                usage=None,
            )
        if len(history) == 1:
            return AgentResponse(
                    response=ToolRequest(call_id="call-2", name="get_tracking", arguments={"order_reference": "ORD-1042"}),
                    usage=None,
                )
        if len(history) == 2:
            return AgentResponse(
                    response=ToolRequest(call_id="call-3", name="get_policy", arguments={"intent": "DELIVERY_DELAY"}),
                    usage=None,
                )
        if len(history) == 3:
            order = history[0].response["result"]
            tracking = history[1].response["result"]
            policy = history[2].response["result"]
            last_update = datetime.fromisoformat(tracking["last_update"])
            threshold = timedelta(hours=policy["stale_threshold_hours"])
            is_stale = self.clock - last_update >= threshold

            finding = Finding(
                code=FindingCode.TRACKING_STALE,
                value=is_stale,
                evidence_refs=[
                    history[1].response["evidence_refs"]["last_update"],
                    history[2].response["evidence_refs"]["stale_threshold_hours"],
                ],
            )

            return AgentResponse(
                    response=Recommendation(
                        intent=Intent.DELIVERY_DELAY,
                        order_reference=order["reference"],
                        findings=[finding],
                        recommended_action=(
                            Action.SUPPORT_ESCALATION if is_stale else Action.HUMAN_REVIEW
                        ),
                        disposition=(
                            Disposition.READY_FOR_REVIEW if is_stale else Disposition.ESCALATE
                        ),
                    ),
                    usage=None,
                )
        raise NotImplementedError("Unsupported history length")


class InvestigationError(RuntimeError):
    """A bounded investigation could not safely produce a recommendation."""

async def retry_read(
    operation,
    *,
    max_attempts: int = 2,
    delay_seconds: float = 0.1,
    jitter_seconds: float = 0.0
):
    if delay_seconds < 0 or not math.isfinite(delay_seconds):
        raise ValueError("delay_seconds must be finite and non-negative")
    if (
        type(jitter_seconds) not in (int, float)
        or not math.isfinite(jitter_seconds)
        or jitter_seconds < 0
    ):
        raise ValueError("jitter_seconds must be finite and non-negative")
    if type(max_attempts) is not int or max_attempts < 1:
        raise ValueError("max_attempts must be a positive integer")
    for attempt in range(1, max_attempts + 1):
        try:
            return await operation()
        except TransientReadError as exc:
            if attempt == max_attempts:
                raise
            hint = exc.retry_after_seconds
            base_delay = delay_seconds if hint is None else max(delay_seconds, hint)
            jitter = random.uniform(0, jitter_seconds)
            await asyncio.sleep(base_delay + jitter)


def _valid_recommendation(
    response: Recommendation, history: list[ToolObservation], case: GoldenCase
) -> bool:
    # This slice supports one finding: tracking staleness.
    observations = {item.request.name: item.response for item in history}
    if not {"get_order", "get_tracking", "get_policy"} <= observations.keys():
        return False
    order = observations["get_order"]["result"]
    tracking = observations["get_tracking"]["result"]
    policy = observations["get_policy"]["result"]
    if (
        response.intent != Intent.DELIVERY_DELAY
        or response.order_reference != order["reference"]
        or tracking["order_reference"] != order["reference"]
        or policy["intent"] != Intent.DELIVERY_DELAY
    ):
        return False

    try:
        updated = datetime.fromisoformat(tracking["last_update"])
        age = case.clock - updated
    except (ValueError, TypeError):
        return False
    if age < timedelta(0):
        return False
    stale = age >= timedelta(hours=policy["stale_threshold_hours"])
    expected_refs = {
        observations["get_tracking"]["evidence_refs"]["last_update"],
        observations["get_policy"]["evidence_refs"]["stale_threshold_hours"],
    }
    if len(response.findings) != 1:
        return False
    finding = response.findings[0]
    if (
        finding.code != FindingCode.TRACKING_STALE
        or type(finding.value) is not bool
        or finding.value != stale
        or len(finding.evidence_refs) != len(expected_refs)
        or set(finding.evidence_refs) != expected_refs
    ):
        return False

    expected_action = Action.SUPPORT_ESCALATION if stale else Action.HUMAN_REVIEW
    expected_disposition = Disposition.READY_FOR_REVIEW if stale else Disposition.ESCALATE
    return (
        response.recommended_action == expected_action
        and response.disposition == expected_disposition
    )

def estimate_input_tokens(history: list[ToolObservation]) -> int:
    tokens = 0
    for el in history:
        el_dict = asdict(el)
        el_str = json.dumps(el_dict)
        tokens += len(el_str.encode("utf-8"))
    return tokens


async def request_with_timeout(
    provider: AgentProvider,
    history: tuple[ToolObservation, ...],
    timeout_seconds: float = 10.0,
    *,
    max_output_tokens: int,
) -> AgentResponse:
    """Request the next response from the provider with a timeout."""

    try:
        async with asyncio.timeout(timeout_seconds):
            return await provider.next_response(history, max_output_tokens=max_output_tokens)
    except asyncio.TimeoutError as exc:
        raise InvestigationError("PROVIDER_TIMEOUT") from exc


async def investigate(
    case: GoldenCase,
    provider: AgentProvider,
    *,
    max_turns: int = 6,
    trace: list[dict[str, str]] | None = None,
    deadline_seconds: float = 20.0,
    max_tool_calls: int = 3,
    max_tokens: int = 5000,
    max_output_tokens: int = 500,
    metrics: dict[str, int | float | str] | None = None,
) -> Recommendation:
    if not 1 <= max_turns <= 6:
        raise ValueError("max_turns must be between 1 and 6")
    if max_tool_calls <= 0:
        raise ValueError("max_tool_calls must be positive")
    if type(max_output_tokens) is not int or max_output_tokens <= 0:
        raise ValueError("max_output_tokens must be a positive integer")

    if not math.isfinite(deadline_seconds) or deadline_seconds <= 0:
        raise ValueError("deadline_seconds must be finite and positive")
    customers = [
        c for c in CUSTOMERS
        if c.verified_email == case.verified_sender and c.tenant_id == case.tenant_id
    ]
    if len(customers) != 1:
        raise InvestigationError("IDENTITY_UNAVAILABLE")
    customer = customers[0]
    references = set(re.findall(r"\bORD-\d+\b", f"{case.subject}\n{case.body}"))
    if len(references) != 1:
        raise InvestigationError("ORDER_REFERENCE_AMBIGUOUS")
    order_reference = next(iter(references))
    history: list[ToolObservation] = []
    seen_ids: set[str] = set()

    loop = asyncio.get_running_loop()
    deadline = loop.time() + deadline_seconds
    tool_call_till_now = 0
    schema_repairs = 0

    budget = TokenBudget(max_tokens)
    model_calls = 0
    calls_without_usage = 0

    try:
        async with asyncio.timeout_at(deadline):
            for _ in range(max_turns):
                estimated_input_tokens = estimate_input_tokens(history)
                if not budget.can_fit(estimated_input_tokens, max_output_tokens):
                    raise InvestigationError("TOKEN_BUDGET_EXCEEDED")
                budget.reserve(estimated_input_tokens, max_output_tokens)
                model_calls += 1
                calls_without_usage += 1
                try:
                    agent_response = await request_with_timeout(provider, tuple(deepcopy(history)), timeout_seconds=10.0, max_output_tokens=max_output_tokens )
                    if not isinstance(agent_response, AgentResponse):
                        raise InvestigationError("INVALID_RESPONSE")
                    response = agent_response.response
                    if agent_response.usage is not None:
                        budget.reconcile(estimated_input_tokens + max_output_tokens, agent_response.usage.input_tokens, agent_response.usage.output_tokens)
                        calls_without_usage -= 1
                except ProviderOutputError as exc:
                    if schema_repairs == 1:
                        raise InvestigationError("INVALID_PROVIDER_OUTPUT") from exc
                    schema_repairs += 1
                    continue
                except ProviderError as exc:
                    raise InvestigationError("PROVIDER_ERROR") from exc

                if budget.tokens_consumed_so_far + budget.reserved_tokens > budget.max_tokens:
                    raise InvestigationError("TOKEN_BUDGET_EXCEEDED")

                if isinstance(response, Recommendation):
                    if not _valid_recommendation(response, history, case):
                        raise InvestigationError("INVALID_EVIDENCE")
                    return response

                if not isinstance(response, ToolRequest):
                    raise InvestigationError("INVALID_RESPONSE")
                if not isinstance(response.name, str) or len(response.name) > 64:
                    raise InvestigationError("INVALID_TOOL_NAME")
                if (
                    not isinstance(response.call_id, str)
                    or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", response.call_id)
                    or response.call_id in seen_ids
                ):
                    raise InvestigationError("INVALID_CALL_ID")
                if any(item.request.name == response.name for item in history):
                    raise InvestigationError("NO_PROGRESS")
                if response.name in {"get_order", "get_tracking"} and (
                    not isinstance(response.arguments, dict)
                    or response.arguments.get("order_reference") != order_reference
                ):
                    raise InvestigationError("ORDER_REFERENCE_MISMATCH")

                if tool_call_till_now >= max_tool_calls:
                    raise InvestigationError("TOOL_BUDGET_EXCEEDED")

                async def read_once():
                    nonlocal tool_call_till_now

                    if tool_call_till_now >= max_tool_calls:
                        raise InvestigationError("TOOL_BUDGET_EXCEEDED")
                    tool_call_till_now +=1
                    return dispatch_tool(
                        call_id=response.call_id,
                        name=response.name,
                        arguments=response.arguments,
                        tenant_id=customer.tenant_id,
                        customer_id=customer.customer_id,
                        workflow_intent=Intent.DELIVERY_DELAY
                    )

                try:
                    tool_response = await retry_read(
                        read_once,
                        max_attempts=2,
                        delay_seconds=0.1,
                    )
                except TransientReadError as exc:
                    raise InvestigationError("READ_RETRIES_EXHAUSTED") from exc
                if trace is not None:
                    trace.append({
                        "call_id": response.call_id,
                        "tool": response.name if response.name in {"get_order", "get_tracking", "get_policy"} else "unknown",
                        "outcome": tool_response.get("error", "OK"),
                    })
                if "error" in tool_response:
                    raise InvestigationError(tool_response["error"])
                if tool_response.get("call_id") != response.call_id:
                    raise InvestigationError("CALL_ID_MISMATCH")
                seen_ids.add(response.call_id)
                history.append(ToolObservation(request=deepcopy(response), response=tool_response))
    except asyncio.TimeoutError as exc:
        raise InvestigationError("DEADLINE_EXCEEDED") from exc
    finally:
        if metrics is not None:
            metrics.update({
                "provider": type(provider).__name__,
                "max_turns": max_turns,
                "max_tool_calls": max_tool_calls,
                "max_tokens": max_tokens,
                "max_output_tokens": max_output_tokens,
                "deadline_seconds": deadline_seconds,
                "model_calls": model_calls,
                "calls_without_usage": calls_without_usage,
                "reported_tokens": budget.tokens_consumed_so_far,
                "reserved_tokens": budget.reserved_tokens,
            })
    raise InvestigationError("TURN_LIMIT")
