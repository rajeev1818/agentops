"""Manually labelled synthetic cases for future classifier evaluation."""

import pytest

from agentops.schemas import Classification, Intent


@pytest.mark.parametrize(
    ("message", "expected_intent", "expected_reference"),
    [
        ("My package is late. ORD-1042", Intent.DELIVERY_DELAY, "ORD-1042"),
        ("What is the status of ORD-1043?", Intent.ORDER_STATUS, "ORD-1043"),
        ("ORD-1044 has no tracking number", Intent.MISSING_TRACKING, "ORD-1044"),
        ("Please cancel ORD-1045", Intent.CANCELLATION_REQUEST, "ORD-1045"),
        ("Can you help me?", Intent.UNKNOWN, None),
    ],
    ids=["delay", "status", "missing-tracking", "cancel", "unclear"],
)
def test_labelled_case_has_valid_schema(
    message: str, expected_intent: Intent, expected_reference: str | None
) -> None:
    assert message.strip()
    label = Classification(intent=expected_intent, order_reference=expected_reference)
    assert label.intent == expected_intent
    assert label.order_reference == expected_reference
