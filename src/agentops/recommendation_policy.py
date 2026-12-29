"""Deterministic evidence and policy validation for recommendations."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from agentops.fixtures import GoldenCase
from agentops.schemas import Action, Disposition, FindingCode, Intent, Recommendation, Finding

if TYPE_CHECKING:
    from agentops.agent_loop import ToolObservation


def validate_recommendation(
    response: Recommendation, history: list[ToolObservation], case: GoldenCase
) -> bool:
    observations = {item.request.name: item.response for item in history}
    if response.intent == Intent.CANCELLATION_REQUEST:
        return _validate_cancellation_proposal(response, observations)

    if response.intent == Intent.RETURN_REFUND_REQUEST:
        # Triage only. No factual claims or business mutations are permitted.
        return (
            response.recommended_action == Action.SUPPORT_ESCALATION
            and response.disposition == Disposition.ESCALATE
            and not response.findings
        )

    if response.intent == Intent.ORDER_STATUS:
        if len(response.findings) != 1:
            return False

        order_observation = next(
            (item for item in history if item.request.name == "get_order"),
            None,
        )
        if order_observation is None:
            return False
        if not validate_order_status_finding(response.findings[0], order_observation):
            return False
        order = order_observation.response["result"]
        return (
            isinstance(order.get("reference"), str)
            and bool(order["reference"])
            and response.order_reference == order["reference"]
            and response.recommended_action == Action.HUMAN_REVIEW
            and response.disposition == Disposition.READY_FOR_REVIEW
        )

    if response.intent == Intent.MISSING_TRACKING:
        if len(response.findings) != 1:
            return False

        order_observation = next(
            (item for item in history if item.request.name == "get_order"),
            None,
        )
        if order_observation is None:
            return False
        try:
            order = order_observation.response["result"]
            policy_response = observations["get_policy"]
            policy = policy_response["result"]
            policy_ref = policy_response["evidence_refs"]["allow_missing_tracking_review"]
            return (
                "error" not in policy_response
                and isinstance(policy_ref, str) and bool(policy_ref)
                and response.order_reference == order["reference"]
                and policy["intent"] == Intent.MISSING_TRACKING
                and policy["allow_missing_tracking_review"] is True
                and response.recommended_action == Action.HUMAN_REVIEW
                and response.disposition == Disposition.ESCALATE
                and validate_missing_tracking_finding(response.findings[0], order_observation)
            )
        except (KeyError, TypeError):
            return False

    # Delivery-delay recommendations use tracking and policy evidence.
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


def is_cancellation_status_eligible(fulfillment_status: str | None) -> bool:
    if fulfillment_status == "UNFULFILLED":
        return True
    return False


def validate_missing_tracking_finding(
    finding: Finding,
    order_observation: ToolObservation,
) -> bool:
    if order_observation.request.name != "get_order":
        return False
    response = order_observation.response
    if not isinstance(response, dict) or "error" in response:
        return False
    order = response.get("result")
    evidence = response.get("evidence_refs")
    if not isinstance(order, dict) or not isinstance(evidence, dict):
        return False
    if "tracking_ref" not in order or order["tracking_ref"] is not None:
        return False
    reference = evidence.get("tracking_ref")
    return (
        finding.code == FindingCode.TRACKING_REFERENCE
        and finding.value is None
        and isinstance(reference, str)
        and bool(reference)
        and finding.evidence_refs == [reference]
    )


def validate_order_status_finding(
    finding: Finding,
    order_observation: ToolObservation,
) -> bool:
    if order_observation.request.name != "get_order":
        return False
    response = order_observation.response
    if not isinstance(response, dict) or "error" in response:
        return False
    order = response.get("result")
    if not isinstance(order, dict) or "error" in order:
        return False
    evidence = response.get("evidence_refs")
    if not isinstance(evidence, dict):
        return False
    reference = evidence.get("fulfillment_status")
    if not isinstance(reference, str) or not reference:
        return False
    status = order.get("fulfillment_status")
    if status not in ("UNFULFILLED", "SHIPPED", "DELIVERED"):
        return False


    return (finding.code == FindingCode.FULFILLMENT_STATUS
        and finding.value == order["fulfillment_status"]
        and finding.evidence_refs == [reference]
    )



def _validate_cancellation_proposal(response: Recommendation, observations: dict) -> bool:
    """Validate a review proposal. This never authorizes or executes cancellation."""
    try:
        order = observations["get_order"]["result"]
        policy = observations["get_policy"]["result"]
        status = order["fulfillment_status"]
        expected_refs = {
            observations["get_order"]["evidence_refs"]["fulfillment_status"],
            observations["get_policy"]["evidence_refs"]["allow_cancellation_proposal"],
        }
        return (
            response.order_reference == order["reference"]
            and policy["intent"] == Intent.CANCELLATION_REQUEST
            and policy["allow_cancellation_proposal"] is True
            and is_cancellation_status_eligible(status)
            and response.recommended_action == Action.PROPOSE_CANCELLATION
            and response.disposition == Disposition.READY_FOR_REVIEW
            and len(response.findings) == 1
            and response.findings[0].code == FindingCode.FULFILLMENT_STATUS
            and response.findings[0].value == status
            and len(response.findings[0].evidence_refs) == len(expected_refs)
            and set(response.findings[0].evidence_refs) == expected_refs
        )
    except (KeyError, TypeError):
        return False
