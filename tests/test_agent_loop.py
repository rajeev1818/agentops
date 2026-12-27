from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch

import pytest

from agentops.agent_loop import (
    InvestigationError,
    ScriptedAgent,
    ToolRequest,
    investigate,
)
from agentops.fixtures import GOLDEN_CASE, TRACKING
from agentops.provider import ProviderRefusalError
from agentops.schemas import Action, Disposition, FindingCode


def test_golden_investigation_returns_grounded_recommendation() -> None:
    result = investigate(GOLDEN_CASE, ScriptedAgent(GOLDEN_CASE.clock))
    assert result.order_reference == "ORD-1042"
    assert result.recommended_action == Action.SUPPORT_ESCALATION
    assert result.disposition == Disposition.READY_FOR_REVIEW
    assert result.findings[0].code == FindingCode.TRACKING_STALE
    assert result.findings[0].value is True


@pytest.mark.parametrize("hours", [71, 72, 73])
def test_stale_boundary_uses_case_clock(hours: int) -> None:
    case = replace(GOLDEN_CASE, clock=TRACKING[0].last_update + timedelta(hours=hours))
    result = investigate(case, ScriptedAgent(case.clock))
    assert result.findings[0].value is (hours >= 72)
    assert result.disposition == (
        Disposition.READY_FOR_REVIEW if hours >= 72 else Disposition.ESCALATE
    )


def test_turn_limit_fails_explicitly() -> None:
    with pytest.raises(InvestigationError, match="TURN_LIMIT"):
        investigate(GOLDEN_CASE, ScriptedAgent(), max_turns=2)


def test_missing_identity_never_dispatches() -> None:
    case = replace(GOLDEN_CASE, verified_sender="unknown@test.invalid")
    with patch("agentops.agent_loop.dispatch_tool") as dispatch:
        with pytest.raises(InvestigationError, match="IDENTITY_UNAVAILABLE"):
            investigate(case, ScriptedAgent())
    dispatch.assert_not_called()


def test_missing_tracking_stops_before_next_turn() -> None:
    with patch("agentops.tools.TRACKING", ()):
        with pytest.raises(InvestigationError, match="TRACKING_UNAVAILABLE"):
            investigate(GOLDEN_CASE, ScriptedAgent())


def test_missing_policy_stops() -> None:
    with patch("agentops.tools.POLICIES", ()):
        with pytest.raises(InvestigationError, match="POLICY_UNAVAILABLE"):
            investigate(GOLDEN_CASE, ScriptedAgent())


def test_unknown_tool_stops() -> None:
    class UnknownTool:
        def next_response(self, history):
            return ToolRequest("call-x", "delete_order", {"order_reference": "ORD-1042"})

    with pytest.raises(InvestigationError, match="UNKNOWN_TOOL"):
        investigate(GOLDEN_CASE, UnknownTool())


def test_repeated_tool_stops() -> None:
    class RepeatedTool:
        def next_response(self, history):
            return ToolRequest(f"call-{len(history)}", "get_order", {"order_reference": "ORD-1042"})

    with pytest.raises(InvestigationError, match="NO_PROGRESS"):
        investigate(GOLDEN_CASE, RepeatedTool())


def test_model_cannot_switch_order() -> None:
    class WrongOrder:
        def next_response(self, history):
            return ToolRequest("call-x", "get_order", {"order_reference": "ORD-9999"})

    with patch("agentops.agent_loop.dispatch_tool") as dispatch:
        with pytest.raises(InvestigationError, match="ORDER_REFERENCE_MISMATCH"):
            investigate(GOLDEN_CASE, WrongOrder())
    dispatch.assert_not_called()


def test_fabricated_evidence_is_rejected() -> None:
    class FabricatedEvidence(ScriptedAgent):
        def next_response(self, history):
            response = super().next_response(history)
            if len(history) == 3:
                response.findings[0].evidence_refs = ["invented"]
            return response

    with pytest.raises(InvestigationError, match="INVALID_EVIDENCE"):
        investigate(GOLDEN_CASE, FabricatedEvidence())


def test_provider_cannot_modify_stored_evidence() -> None:
    class TamperedHistory(ScriptedAgent):
        def next_response(self, history):
            if len(history) == 3:
                history[1].response["evidence_refs"]["last_update"] = "invented"
            return super().next_response(history)

    with pytest.raises(InvestigationError, match="INVALID_EVIDENCE"):
        investigate(GOLDEN_CASE, TamperedHistory())


def test_provider_refusal_is_distinct_from_unknown_intent() -> None:
    class RefusingAgent:
        def next_response(self, history):
            raise ProviderRefusalError("private provider detail")

    with pytest.raises(InvestigationError, match="^PROVIDER_ERROR$"):
        investigate(GOLDEN_CASE, RefusingAgent())
