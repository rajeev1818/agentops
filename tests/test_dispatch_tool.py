from dataclasses import replace
from unittest.mock import patch

import pytest

from agentops.schemas import Intent
from agentops.fixtures import ORDERS
from agentops.tools import dispatch_tool


def test_dispatch_returns_scoped_result_and_preserves_call_id() -> None:
    result = dispatch_tool(
        "call-123", "get_order", {"order_reference": "ORD-1042"},
        workflow_intent=Intent.DELIVERY_DELAY, tenant_id="tenant-a", customer_id="cid-01",
    )
    assert result == {
        "call_id": "call-123",
        "evidence_refs": {
            "fulfillment_status": "order:order-a-1:v1:fulfillment_status",
            "tracking_ref": "order:order-a-1:v1:tracking_ref",
        },
        "result": {
            "order_id": "order-a-1", "version": 1, "reference": "ORD-1042",
            "fulfillment_status": "SHIPPED", "tracking_ref": "track-a-1",
        },
    }


def test_order_without_tracking_reference_has_evidence() -> None:
    order = replace(ORDERS[0], tracking_ref=None)
    with patch("agentops.tools.ORDERS", (order,)):
        result = dispatch_tool(
            "call-null", "get_order", {"order_reference": order.reference},
            workflow_intent=Intent.DELIVERY_DELAY,
            tenant_id=order.tenant_id, customer_id=order.customer_id,
        )
        tracking = dispatch_tool(
            "call-tracking", "get_tracking", {"order_reference": order.reference},
            workflow_intent=Intent.DELIVERY_DELAY,
            tenant_id=order.tenant_id, customer_id=order.customer_id,
        )
    assert result["result"]["tracking_ref"] is None
    assert result["evidence_refs"]["tracking_ref"] == "order:order-a-1:v1:tracking_ref"
    assert tracking == {"call_id": "call-tracking", "error": "TRACKING_UNAVAILABLE"}


def test_dispatch_denies_wrong_customer_without_disclosing_order() -> None:
    result = dispatch_tool(
        "call-456", "get_order", {"order_reference": "ORD-1042"},
        workflow_intent=Intent.DELIVERY_DELAY, tenant_id="tenant-a", customer_id="cid-02",
    )
    assert result == {"call_id": "call-456", "error": "ORDER_UNAVAILABLE"}


def test_dispatch_unknown_order_has_same_error_as_unauthorized() -> None:
    result = dispatch_tool(
        "call-789", "get_order", {"order_reference": "ORD-9999"},
        workflow_intent=Intent.DELIVERY_DELAY, tenant_id="tenant-a", customer_id="cid-01",
    )
    assert result == {"call_id": "call-789", "error": "ORDER_UNAVAILABLE"}


@pytest.mark.parametrize(
    "arguments",
    [
        None,
        [],
        "not-json",
        {},
        {"order_reference": ""},
        {"order_reference": 1042},
        {"order_reference": "ORD-1042", "tenant_id": "tenant-b"},
        {"order_reference": "ORD-1042", "customer_id": "cid-02"},
    ],
)
def test_invalid_arguments_preserve_id_and_do_not_run_lookup(arguments: object) -> None:
    with patch("agentops.tools.get_order") as lookup:
        result = dispatch_tool(
            "call-invalid", "get_order", arguments,
            workflow_intent=Intent.DELIVERY_DELAY, tenant_id="tenant-a", customer_id="cid-01",
        )
    lookup.assert_not_called()
    assert result == {"call_id": "call-invalid", "error": "INVALID_ARGUMENTS"}


def test_unknown_tool_never_runs_lookup() -> None:
    with patch("agentops.tools.get_order") as lookup:
        result = dispatch_tool(
            "call-unknown", "delete_order", {"order_reference": "ORD-1042"},
            workflow_intent=Intent.DELIVERY_DELAY, tenant_id="tenant-a", customer_id="cid-01",
        )
    lookup.assert_not_called()
    assert result == {"call_id": "call-unknown", "error": "UNKNOWN_TOOL"}
