"""Agent investigation loop. Implement this module for AO-004."""

from dataclasses import dataclass
from copy import deepcopy
from typing import Protocol
from datetime import datetime, timedelta
import re
from agentops.fixtures import GOLDEN_CASE, GoldenCase, CUSTOMERS
from agentops.provider import ProviderError
from agentops.schemas import (
    Action, Disposition, Finding, FindingCode, Intent, Recommendation,
)
from agentops.tools import dispatch_tool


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


class AgentProvider(Protocol):
    """A provider of agent services."""

    def next_response(self, history: tuple[ToolObservation, ...]) -> ToolRequest | Recommendation:
        """Return the next tool request or recommendation based on the history of observations."""
        ...


class ScriptedAgent:
    def __init__(self, clock: datetime = GOLDEN_CASE.clock) -> None:
        self.clock = clock

    def next_response(self, history: tuple[ToolObservation, ...]) -> ToolRequest | Recommendation:
        """Return the next tool request or recommendation based on the history of observations."""
        if not history:
            return ToolRequest(call_id="call-1", name="get_order", arguments={"order_reference": "ORD-1042"})
        if len(history) == 1:
            return ToolRequest(call_id="call-2", name="get_tracking", arguments={"order_reference": "ORD-1042"})
        if len(history) == 2:
            return ToolRequest(call_id="call-3", name="get_policy", arguments={"intent": "DELIVERY_DELAY"})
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

            return Recommendation(
                intent=Intent.DELIVERY_DELAY,
                order_reference=order["reference"],
                findings=[finding],
                recommended_action=(
                    Action.SUPPORT_ESCALATION if is_stale else Action.HUMAN_REVIEW
                ),
                disposition=(
                    Disposition.READY_FOR_REVIEW if is_stale else Disposition.ESCALATE
                ),
            )

        raise NotImplementedError("Unsupported history length")


class InvestigationError(RuntimeError):
    """A bounded investigation could not safely produce a recommendation."""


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


def investigate(
    case: GoldenCase,
    provider: AgentProvider,
    *,
    max_turns: int = 6,
    trace: list[dict[str, str]] | None = None,
) -> Recommendation:
    if not 1 <= max_turns <= 6:
        raise ValueError("max_turns must be between 1 and 6")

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

    for _ in range(max_turns):
        try:
            # A provider must not be able to alter the evidence retained here.
            response = provider.next_response(tuple(deepcopy(history)))
        except ProviderError as exc:
            raise InvestigationError("PROVIDER_ERROR") from exc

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

        tool_response = dispatch_tool(
            call_id=response.call_id,
            name=response.name,
            arguments=response.arguments,
            tenant_id=customer.tenant_id,
            customer_id=customer.customer_id,
            workflow_intent=Intent.DELIVERY_DELAY
        )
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

    raise InvestigationError("TURN_LIMIT")
