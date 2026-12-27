from unittest.mock import patch

import pytest

from agentops.schemas import Intent
from agentops.tools import dispatch_tool


@pytest.mark.parametrize(
    ("name", "version", "workflow", "arguments", "error"),
    [
        ("get_order", "9.0", Intent.DELIVERY_DELAY, {"order_reference": "ORD-1042"}, "UNSUPPORTED_VERSION"),
        ("get_tracking", "1.0", Intent.ORDER_STATUS, {"order_reference": "ORD-1042"}, "TOOL_NOT_ALLOWED"),
        ("get_policy", "1.0", Intent.ORDER_STATUS, {"intent": "DELIVERY_DELAY"}, "TOOL_NOT_ALLOWED"),
        ("issue_refund", "1.0", Intent.DELIVERY_DELAY, {}, "UNKNOWN_TOOL"),
    ],
)
def test_rejected_capabilities_never_invoke_lookups(
    name: str, version: str, workflow: Intent, arguments: dict, error: str
) -> None:
    with (
        patch("agentops.tools.get_order") as order,
        patch("agentops.tools.get_tracking") as tracking,
        patch("agentops.tools.get_policy") as policy,
    ):
        result = dispatch_tool(
            "call-1", name, arguments, tenant_id="tenant-a", customer_id="cid-01",
            version=version, workflow_intent=workflow,
        )
    assert result == {"call_id": "call-1", "error": error}
    order.assert_not_called()
    tracking.assert_not_called()
    policy.assert_not_called()


def test_supported_version_executes_scoped_lookup() -> None:
    result = dispatch_tool(
        "call-2", "get_order", {"order_reference": "ORD-1042"},
        tenant_id="tenant-a", customer_id="cid-01",
        version="1.0", workflow_intent=Intent.DELIVERY_DELAY,
    )
    assert result["call_id"] == "call-2"
    assert result["result"]["order_id"] == "order-a-1"


def test_registered_tool_still_requires_order_ownership() -> None:
    result = dispatch_tool(
        "call-3", "get_order", {"order_reference": "ORD-1042"},
        tenant_id="tenant-a", customer_id="cid-02",
        workflow_intent=Intent.DELIVERY_DELAY,
    )
    assert result == {"call_id": "call-3", "error": "ORDER_UNAVAILABLE"}


def test_policy_argument_cannot_switch_server_workflow() -> None:
    with patch("agentops.tools.get_policy") as policy:
        result = dispatch_tool(
            "call-4", "get_policy", {"intent": "ORDER_STATUS"},
            tenant_id="tenant-a", customer_id="cid-01",
            workflow_intent=Intent.DELIVERY_DELAY,
        )
    assert result == {"call_id": "call-4", "error": "TOOL_NOT_ALLOWED"}
    policy.assert_not_called()


@pytest.mark.parametrize("field", ["role", "tenant_id", "customer_id"])
def test_forged_identity_fields_are_rejected_before_lookup(field: str) -> None:
    with patch("agentops.tools.get_order") as order:
        result = dispatch_tool(
            "call-5", "get_order", {"order_reference": "ORD-1042", field: "admin"},
            tenant_id="tenant-a", customer_id="cid-01",
            workflow_intent=Intent.DELIVERY_DELAY,
        )
    assert result == {"call_id": "call-5", "error": "INVALID_ARGUMENTS"}
    order.assert_not_called()
