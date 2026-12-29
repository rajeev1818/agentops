from dataclasses import replace
from unittest.mock import patch

import pytest
from pydantic import ValidationError

from agentops.agent_loop import ToolObservation, ToolRequest
from agentops.fixtures import GOLDEN_CASE, ORDERS, POLICIES
from agentops.recommendation_policy import (
    is_cancellation_status_eligible,
    validate_missing_tracking_finding,
    validate_order_status_finding,
    validate_recommendation,
)
from agentops.schemas import Action, Disposition, Finding, FindingCode, Intent, Recommendation
from agentops.tools import dispatch_tool


@pytest.mark.parametrize(
    ("status", "eligible"),
    [
        ("UNFULFILLED", True),
        ("SHIPPED", False),
        ("DELIVERED", False),
        (None, False),
        ("UNKNOWN", False),
        ("", False),
        ("unfulfilled", False),
        ("UNFULFILLED ", False),
    ],
)
def test_cancellation_status_eligibility(status: str | None, eligible: bool) -> None:
    assert is_cancellation_status_eligible(status) is eligible


def cancellation_case(status="UNFULFILLED", allow=True):
    order = replace(ORDERS[0], fulfillment_status=status)
    policies = tuple(
        replace(p, allow_cancellation_proposal=allow)
        if p.intent == Intent.CANCELLATION_REQUEST else p
        for p in POLICIES
    )
    history = []
    with patch("agentops.tools.ORDERS", (order,)), patch("agentops.tools.POLICIES", policies):
        for call_id, name, arguments in [
            ("c1", "get_order", {"order_reference": order.reference}),
            ("c2", "get_policy", {"intent": Intent.CANCELLATION_REQUEST}),
        ]:
            result = dispatch_tool(
                call_id, name, arguments, tenant_id=order.tenant_id,
                customer_id=order.customer_id, workflow_intent=Intent.CANCELLATION_REQUEST,
            )
            history.append(ToolObservation(ToolRequest(call_id, name, arguments), result))
    recommendation = Recommendation(
        intent=Intent.CANCELLATION_REQUEST,
        order_reference=order.reference,
        findings=[Finding(
            code=FindingCode.FULFILLMENT_STATUS,
            value=status,
            evidence_refs=[
                history[0].response["evidence_refs"]["fulfillment_status"],
                history[1].response["evidence_refs"]["allow_cancellation_proposal"],
            ],
        )],
        recommended_action=Action.PROPOSE_CANCELLATION,
        disposition=Disposition.READY_FOR_REVIEW,
    )
    return recommendation, history


def test_cancellation_proposal_requires_status_and_policy_evidence() -> None:
    proposal, history = cancellation_case()
    assert validate_recommendation(proposal, history, GOLDEN_CASE)
    proposal.findings[0].evidence_refs[0] = "invented"
    assert not validate_recommendation(proposal, history, GOLDEN_CASE)


@pytest.mark.parametrize("status", ["SHIPPED", "DELIVERED", "UNKNOWN"])
def test_cancellation_proposal_rejected_for_ineligible_status(status) -> None:
    proposal, history = cancellation_case(status)
    assert not validate_recommendation(proposal, history, GOLDEN_CASE)


def test_cancellation_proposal_requires_explicit_policy_permission() -> None:
    proposal, history = cancellation_case(allow=False)
    assert not validate_recommendation(proposal, history, GOLDEN_CASE)


def test_cancellation_proposal_requires_both_observations() -> None:
    proposal, history = cancellation_case()
    assert not validate_recommendation(proposal, history[:1], GOLDEN_CASE)
    history[1] = replace(history[1], response={"call_id": "c2", "error": "POLICY_UNAVAILABLE"})
    assert not validate_recommendation(proposal, history, GOLDEN_CASE)


def test_cancellation_policy_is_tenant_scoped() -> None:
    result = dispatch_tool(
        "c1", "get_policy", {"intent": Intent.CANCELLATION_REQUEST},
        tenant_id="tenant-b", customer_id="cid-02",
        workflow_intent=Intent.CANCELLATION_REQUEST,
    )
    assert result == {"call_id": "c1", "error": "POLICY_UNAVAILABLE"}


def test_cancellation_proposal_cannot_claim_another_order() -> None:
    proposal, history = cancellation_case()
    proposal.order_reference = "ORD-9999"
    assert not validate_recommendation(proposal, history, GOLDEN_CASE)


def missing_tracking_evidence():
    order = replace(ORDERS[0], tracking_ref=None)
    arguments = {"order_reference": order.reference}
    with patch("agentops.tools.ORDERS", (order,)):
        response = dispatch_tool(
            "c1", "get_order", arguments, tenant_id=order.tenant_id,
            customer_id=order.customer_id, workflow_intent=Intent.DELIVERY_DELAY,
        )
    observation = ToolObservation(ToolRequest("c1", "get_order", arguments), response)
    finding = Finding(
        code=FindingCode.TRACKING_REFERENCE, value=None,
        evidence_refs=["order:order-a-1:v1:tracking_ref"],
    )
    return finding, observation


def test_missing_tracking_finding_accepts_matching_order_evidence() -> None:
    finding, observation = missing_tracking_evidence()
    assert validate_missing_tracking_finding(finding, observation)


@pytest.mark.parametrize("case", [
    "reference_exists", "field_absent", "lookup_error", "wrong_tool",
    "invented_evidence", "wrong_value", "wrong_code", "missing_evidence",
])
def test_missing_tracking_finding_rejects_unsupported_claims(case: str) -> None:
    finding, observation = missing_tracking_evidence()
    response = observation.response
    if case == "reference_exists":
        response["result"]["tracking_ref"] = "track-a-1"
    elif case == "field_absent":
        del response["result"]["tracking_ref"]
    elif case == "lookup_error":
        observation = replace(observation, response={"call_id": "c1", "error": "TIMEOUT"})
    elif case == "wrong_tool":
        observation = replace(observation, request=replace(observation.request, name="get_tracking"))
    elif case == "invented_evidence":
        finding.evidence_refs = ["invented"]
    elif case == "wrong_value":
        finding.value = "missing"
    elif case == "wrong_code":
        finding.code = FindingCode.TRACKING_STATUS
    elif case == "missing_evidence":
        del response["evidence_refs"]["tracking_ref"]
    assert not validate_missing_tracking_finding(finding, observation)


def missing_tracking_recommendation():
    finding, order = missing_tracking_evidence()
    arguments = {"intent": Intent.MISSING_TRACKING}
    policy = dispatch_tool(
        "c2", "get_policy", arguments, tenant_id="tenant-a", customer_id="cid-01",
        workflow_intent=Intent.MISSING_TRACKING,
    )
    history = [order, ToolObservation(ToolRequest("c2", "get_policy", arguments), policy)]
    return Recommendation(
        intent=Intent.MISSING_TRACKING, order_reference="ORD-1042", findings=[finding],
        recommended_action=Action.HUMAN_REVIEW, disposition=Disposition.ESCALATE,
    ), history


def test_missing_tracking_recommendation_accepts_scoped_policy_and_evidence() -> None:
    proposal, history = missing_tracking_recommendation()
    assert validate_recommendation(proposal, history, GOLDEN_CASE)


@pytest.mark.parametrize("case", [
    "wrong_order", "wrong_action", "wrong_disposition", "policy_denied",
    "wrong_policy", "policy_missing", "policy_error", "missing_policy_evidence",
    "invented_finding", "no_findings", "extra_finding",
])
def test_missing_tracking_recommendation_rejects_unsupported_outcomes(case: str) -> None:
    proposal, history = missing_tracking_recommendation()
    if case == "wrong_order":
        proposal.order_reference = "ORD-9999"
    elif case == "wrong_action":
        proposal.recommended_action = Action.PROPOSE_CANCELLATION
    elif case == "wrong_disposition":
        proposal.disposition = Disposition.READY_FOR_REVIEW
    elif case == "policy_denied":
        history[1].response["result"]["allow_missing_tracking_review"] = False
    elif case == "wrong_policy":
        history[1].response["result"]["intent"] = Intent.DELIVERY_DELAY
    elif case == "policy_missing":
        history.pop()
    elif case == "policy_error":
        history[1] = replace(history[1], response={"call_id": "c2", "error": "TIMEOUT"})
    elif case == "missing_policy_evidence":
        del history[1].response["evidence_refs"]["allow_missing_tracking_review"]
    elif case == "invented_finding":
        proposal.findings[0].evidence_refs = ["invented"]
    elif case == "no_findings":
        proposal.findings = []
    elif case == "extra_finding":
        proposal.findings.append(proposal.findings[0])
    assert not validate_recommendation(proposal, history, GOLDEN_CASE)


def order_status_evidence(status="SHIPPED"):
    order = replace(ORDERS[0], fulfillment_status=status)
    arguments = {"order_reference": order.reference}
    with patch("agentops.tools.ORDERS", (order,)):
        response = dispatch_tool(
            "c1", "get_order", arguments, tenant_id=order.tenant_id,
            customer_id=order.customer_id, workflow_intent=Intent.ORDER_STATUS,
        )
    observation = ToolObservation(ToolRequest("c1", "get_order", arguments), response)
    finding = Finding(
        code=FindingCode.FULFILLMENT_STATUS, value=status,
        evidence_refs=["order:order-a-1:v1:fulfillment_status"],
    )
    return finding, observation


@pytest.mark.parametrize("status", ["UNFULFILLED", "SHIPPED", "DELIVERED"])
def test_order_status_finding_accepts_recorded_status(status: str) -> None:
    finding, observation = order_status_evidence(status)
    assert validate_order_status_finding(finding, observation)


@pytest.mark.parametrize("case", [
    "wrong_status", "unknown_status", "missing_status", "null_status",
    "invented_evidence", "missing_evidence", "lookup_error", "wrong_tool", "wrong_code",
])
def test_order_status_finding_rejects_unsupported_claims(case: str) -> None:
    finding, observation = order_status_evidence()
    response = observation.response
    if case == "wrong_status":
        finding.value = "DELIVERED"
    elif case == "unknown_status":
        response["result"]["fulfillment_status"] = "UNKNOWN"
        finding.value = "UNKNOWN"
    elif case == "missing_status":
        del response["result"]["fulfillment_status"]
    elif case == "null_status":
        response["result"]["fulfillment_status"] = None
        finding.value = None
    elif case == "invented_evidence":
        finding.evidence_refs = ["invented"]
    elif case == "missing_evidence":
        del response["evidence_refs"]["fulfillment_status"]
    elif case == "lookup_error":
        observation = replace(observation, response={"call_id": "c1", "error": "TIMEOUT"})
    elif case == "wrong_tool":
        observation = replace(observation, request=replace(observation.request, name="get_tracking"))
    elif case == "wrong_code":
        finding.code = FindingCode.TRACKING_STATUS
    assert not validate_order_status_finding(finding, observation)


def order_status_recommendation():
    finding, order = order_status_evidence()
    return Recommendation(
        intent=Intent.ORDER_STATUS, order_reference="ORD-1042", findings=[finding],
        recommended_action=Action.HUMAN_REVIEW, disposition=Disposition.READY_FOR_REVIEW,
    ), [order]


def test_order_status_recommendation_accepts_matching_evidence() -> None:
    proposal, history = order_status_recommendation()
    assert validate_recommendation(proposal, history, GOLDEN_CASE)


@pytest.mark.parametrize("case", [
    "wrong_order", "invented_status", "missing_order", "failed_order", "wrong_action",
    "wrong_disposition", "no_findings", "extra_finding", "invented_evidence",
])
def test_order_status_recommendation_rejects_unsupported_outcomes(case: str) -> None:
    proposal, history = order_status_recommendation()
    if case == "wrong_order":
        proposal.order_reference = "ORD-9999"
    elif case == "invented_status":
        proposal.findings[0].value = "DELIVERED"
    elif case == "missing_order":
        history.clear()
    elif case == "failed_order":
        history[0] = replace(history[0], response={"call_id": "c1", "error": "TIMEOUT"})
    elif case == "wrong_action":
        proposal.recommended_action = Action.PROPOSE_CANCELLATION
    elif case == "wrong_disposition":
        proposal.disposition = Disposition.ESCALATE
    elif case == "no_findings":
        proposal.findings = []
    elif case == "extra_finding":
        proposal.findings.append(proposal.findings[0])
    elif case == "invented_evidence":
        proposal.findings[0].evidence_refs = ["invented"]
    assert not validate_recommendation(proposal, history, GOLDEN_CASE)


def test_order_status_recommendation_accepts_order_later_in_history() -> None:
    proposal, history = order_status_recommendation()
    unrelated = ToolObservation(
        ToolRequest("c2", "get_policy", {"intent": Intent.DELIVERY_DELAY}),
        {"call_id": "c2", "error": "POLICY_UNAVAILABLE"},
    )
    assert validate_recommendation(proposal, [unrelated, *history], GOLDEN_CASE)
    assert validate_recommendation(proposal, [*history, unrelated], GOLDEN_CASE)


def refund_triage() -> Recommendation:
    return Recommendation(
        intent=Intent.RETURN_REFUND_REQUEST,
        order_reference=None,
        findings=[],
        recommended_action=Action.SUPPORT_ESCALATION,
        disposition=Disposition.ESCALATE,
    )


def test_refund_request_can_escalate_without_claiming_facts() -> None:
    assert validate_recommendation(refund_triage(), [], GOLDEN_CASE)


@pytest.mark.parametrize("action", [Action.HUMAN_REVIEW, Action.PROPOSE_CANCELLATION])
def test_refund_request_rejects_other_actions(action: Action) -> None:
    proposal = refund_triage()
    proposal.recommended_action = action
    assert not validate_recommendation(proposal, [], GOLDEN_CASE)


def test_refund_request_rejects_ready_for_review() -> None:
    proposal = refund_triage()
    proposal.disposition = Disposition.READY_FOR_REVIEW
    assert not validate_recommendation(proposal, [], GOLDEN_CASE)


@pytest.mark.parametrize("claim", ["Refund completed", "Compensation guaranteed", "Delivery guaranteed tomorrow"])
def test_refund_triage_rejects_unsupported_claims(claim: str) -> None:
    proposal = refund_triage()
    proposal.findings = [Finding(
        code=FindingCode.FULFILLMENT_STATUS, value=claim, evidence_refs=["invented"],
    )]
    assert not validate_recommendation(proposal, [], GOLDEN_CASE)


@pytest.mark.parametrize("action", ["ISSUE_REFUND", "PROMISE_COMPENSATION"])
def test_refund_actions_are_not_in_schema(action: str) -> None:
    data = refund_triage().model_dump()
    data["recommended_action"] = action
    with pytest.raises(ValidationError):
        Recommendation.model_validate(data)


def test_guaranteed_eta_cannot_be_added_to_recommendation() -> None:
    proposal, _ = order_status_recommendation()
    data = proposal.model_dump()
    data["guaranteed_delivery_date"] = "2026-12-26"
    with pytest.raises(ValidationError):
        Recommendation.model_validate(data)
